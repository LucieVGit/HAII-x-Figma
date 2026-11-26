# UXmethod

UXmethod is a Streamlit application that helps a UX team move from an open
question to grounded ideas. It follows the first three phases of the book-based
methodology:

1. **Planning**: project definition, secondary research, recruitment, and
   ethics.
2. **Exploration**: interviews, focus groups, observation, surveys, and
   cultural probes.
3. **Ideation**: brainstorming, ideation cards, design studio, experience maps,
   personas, and generative techniques.

The Streamlit application is the canonical interface. The React/Figma files in
`src/` are visual reference code and are not the production Gemini integration.

## Architecture

The application has two main Python modules:

- `app.py`: Streamlit entry point, UI rendering, UX methodology content,
  session state, callbacks, notebook editing, suggestions, and Markdown export.
- `ai.py`: Gemini client configuration, prompts, model fallback, response
  parsing, and AI-specific fallbacks.

The application is server-side:

```text
Browser
  -> Streamlit app (app.py)
      -> Gemini client (ai.py)
          -> Gemini API
```

The Gemini API key is never intentionally sent to the browser. The browser
communicates with Streamlit, and Streamlit calls Gemini.

## Installation and configuration

### Windows

```bash
cd streamlit_app
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
streamlit run app.py
```

### macOS/Linux

```bash
cd streamlit_app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

For local development, create an ignored `.env` file at the repository root.
The application accepts these API-key names, in this order:

1. `GEMINI_API_KEY`
2. `GOOGLE_API_KEY`
3. `VITE_GEMINI_API_KEY`
4. `VITE_GOOGLE_API_KEY`

Streamlit Secrets can provide `GEMINI_API_KEY` or `GOOGLE_API_KEY` instead.
Never commit a key or put it in frontend code.

The model can be configured with:

```dotenv
GEMINI_MODEL=gemini-3.8-flash
```

If no model variable is set, the default is `gemini-3.8-flash`. The fallback
models configured in `ai.py` are `gemini-3.7-flash`, `gemini-3.5-flash`, and
`gemini-3.5-flash-lite`. The client is cached with Streamlit
`@st.cache_resource` and uses a 20-second HTTP timeout.

## Main user features

### Project overview

The overview lets the user name a project and choose one of the three
methodology phases. The project name is kept in Streamlit session state and is
shown in the header.

### Method notebooks

Each of the 15 methods has its own notebook. Text is edited in a `st.text_area`
except brainstorming method 9, which accepts one idea at a time through a
`st.text_input`.

Notebook content is held in:

```python
st.session_state.notebooks
```

The notebook is the main input sent to Gemini. For a hint, only the current
method's notebook is sent. For project-wide ideation features, the
completed project context combines the relevant notebooks and labels each
section with its method code and title.

### AI hints (right column)

The right column is the **AI hints** panel. A hint pops up there as a bubble when the
user pauses for 30 s, or when they click **Need a hint?**. Gemini writes one short next
step from the current notebook with `generate_hint()`, together with its confidence.
Inside the bubble, the user can:

- **✓ Accept**: the hint moves to the **Kept hints** list below. The notebook text is
  not changed. Kept hints are included in the Markdown export.
- **✕ Ignore**: the hint is closed.

Hints cannot be overridden: only the brainstorming prompts can be edited (see G4 below).
When Gemini is unavailable, a pre-written tip is shown instead, without a confidence badge.

### Brainstorming prompt bank

On method 9, when the user clicks **Generate for this project**, the prompt bank sends
the project context to Gemini and requests six short prompts as JSON, `{"prompts":[{"text": "...", "confidence": 0-100}]}`.
Prompts shorter than 13 characters are dropped and at most six are kept. If the JSON
cannot be parsed, the response is read line by line with a confidence of 50.

Each prompt shows a confidence badge and Accept / Override / Ignore buttons. Accepting
a prompt (or the user's edited version) appends it to the brainstorming notebook.

### Idea landscape

The map is made only when the user clicks **Map my ideas**, and the user can hide it.
The brainstorming notebook is converted into one idea per non-empty line.
Bullets and numeric prefixes are removed. Gemini is asked to return an object
like:

```json
{
  "ideas": [
    {
      "id": 1,
      "dimension": "Promising direction",
      "x": 35,
      "y": 70
    }
  ]
}
```

`x` and `y` are clamped locally to the range 0–100. If Gemini is unavailable,
returns an unusable response, or raises an exception, deterministic local
coordinates and the label `Needs review` are used.

### Export

The sidebar provides **Download notes (.md)**. The generated Markdown includes
all methodology notebooks and team notes. It is the only persistent export
provided by the application.

## Gemini request and response handling

The common `call_gemini()` function calls the Google GenAI SDK:

```python
client.models.generate_content(
    model=model,
    contents=prompt,
    config=config,
)
```

For hints, the prompt bank and the idea landscape, the configuration currently sets:

```python
response_mime_type="application/json"
```

This requests JSON, but it is **not strict Structured Output**. The current
code does not provide `response_json_schema`, Pydantic models, or a JSON Schema.
The expected structure is described in the natural-language prompt and then
parsed locally with `json.loads()`.

Consequently:

- the model is not aware of Python's parser or UI types;
- the prompt describes the expected keys and values;
- `json.loads()` checks JSON syntax;
- Python code performs only partial shape and value validation;
- malformed or unexpected responses can still occur.

The application does not currently use Gemini tool/function calling. Tool
calling would be a separate mechanism for having Gemini request an explicit
server-side function. It is not required for the current hint, prompt-bank,
or idea-landscape output.

For stricter guarantees, the hint, prompt-bank and idea-landscape calls should use
`response_json_schema` and local typed validation. Local validation should
still remain in place because API output must never be trusted blindly.

## State, persistence, and logging

The application stores state in `st.session_state`, including:

- `notebooks`;
- `hint`, `kept_hints` and `kept_checks`;
- `ai_prompts`;
- `prompt_status`;
- `last_model`;
- project name and navigation state.

This is session state, not a database. Notes, kept hints, prompts, and model
selection are lost when the Streamlit session ends unless the user downloads
the Markdown export.

The application does not log Gemini prompts, raw responses, or notebook
contents. It does log the user's decisions on AI proposals (see below). Gemini responses are parsed and transformed in memory.
Streamlit and the underlying SDK may still produce their own runtime or
network logs outside the application code.

Errors are converted into a short status message for the UI with `short_error()` from
`ai.py`. When a hint cannot be generated, a pre-written tip is used.

## Decision logging and reliance study

Every AI proposal the user can act on is shown with a **confidence badge**:

- **AI hints** have **Accept** and **Ignore** inside the hint bubble.
- **Brainstorming prompts** have the question **"What do you want to do?"** with
  **Accept**, **Override** and **Ignore** (see G4 below).

- Gemini states a `confidence` (0–100) for each item. The badge shows it, e.g.
  "● High confidence · 82 %".
- `ai_confidence_level` is **low** below 33.33 %, **medium** from 33.33 to 66.66 %, and
  **high** above 66.66 %.

Each decision appends one JSON line to `streamlit_app/logs/decisions.jsonl`. This file is
git-ignored and is never served by Streamlit. The code is in `telemetry.py`.

| Field | Meaning |
| --- | --- |
| `ai_confidence`, `ai_confidence_level` | Confidence shown to the user, and its level |
| `human_action` | `accept`, `override` or `ignore` (older logs used `reject`, which is read as `ignore`) |
| `decision_time_ms` | Time from the first render of the card to the click, measured on the server |
| `ai_correct` | Ground truth: `1` or `0` for seeded and example items, `null` for Gemini items |
| `origin` | `gemini`, `seeded` (a planted test item) or `example` (the default cards) |
| `source`, `phase`, `method_code`, `rank`, `suggestion_type`, `importance`, `text`, `model`, `session_id`, `timestamp`, `confidence_missing` | Context |

Each item is logged at most once per session. Neither the project name nor the notebook
text is logged.

**Seeded test items.** `SEEDED_SUGGESTIONS` and `SEEDED_PROMPTS` in `app.py` are planted
items with known correctness. Some are *confident errors* (high confidence, wrong advice),
which test over-reliance. Others are *unconfident correct* items, which test
under-reliance.

- With the AI on, about **one hint in three** is a seeded statement
  (`SEED_HINT_RATE`), as long as unused seeds remain for the phase.
- One seeded prompt is mixed into each prompt-bank generation.
- Nothing in the UI marks seeded items as different.
- With the AI off, the same statements are shown in the Methodology check.
- For Gemini items, acceptance is used as a stand-in for correctness.
- Older logs may also contain the former coach *example* cards, which count as correct.

## G3: help timing and conditions

**When the AI helps.** AI help appears only at two moments:

- `trigger = auto_after_k_time`: no user activity for **30 s** (`IDLE_SECONDS` in
  `telemetry.py`). A hint bubble pops up in the right column. Gemini writes it from the
  current notebook (`generate_hint()` in `ai.py`), together with its confidence in the
  hint, which the card shows as a confidence badge. If Gemini is unavailable, a pre-written
  tip from `HINT_TIPS` in `app.py` is used instead. At most one automatic nudge is shown
  per idle period.
- `trigger = press_button`: the user asks for help with **Need a hint?**, **Generate for
  this project** or **Map my ideas**.

Help never blocks the user. A hint can be accepted, which keeps it in the right
column, or ignored. The prompt bank and the idea map can be hidden. Nothing is generated by Gemini
when a page opens.

**Idle detection is server-side.** A Streamlit fragment checks every 5 s. Streamlit only
receives text once the field loses focus or Enter is pressed, so typing for 30 s without
leaving the field can still trigger a nudge.

**Conditions and trials.** The sidebar toggle **AI assistance** switches between two
conditions:

- `human_ai`: the normal app.
- `human`: no AI at all. The right column becomes a neutral **Methodology check**. It
  shows the phase's seeded statements without the AI label or the confidence badge,
  one at a time, in the same bubble, with Accept / Ignore. Accepted statements go to a
  "Kept statements" list. Seed usage is tracked per
  condition.

A **trial** is a continuous stretch on one method page in one condition. A new
`trial_id` starts whenever the page or the toggle changes. Every decision also records
`trial_id` and `condition`. The AI's confidence is still logged in the `human`
condition, where it was not shown, because it is needed to score "AI alone".

**Event log.** `logs/events.jsonl` has one line per event:

| Field | Meaning |
| --- | --- |
| `event_type` | `trial_start`, `show_hint`, `use_hint`, `dismiss_hint` (older logs may also have `override_hint`) |
| `trigger` | `auto_after_k_time` or `press_button` |
| `hint_kind` | `nudge`, `prompt_bank`, `idea_map` |
| `trial_id`, `condition`, `method_code` | Trial context |
| `hint_id`, `text`, `idle_seconds`, `hint_source` | The help that was shown (`hint_source` is `gemini` or `tip`) |
| `ai_confidence`, `ai_confidence_level` | The AI's confidence in a nudge; the mean confidence of the prompts for a prompt bank; empty for pre-written tips and the idea map |
| `decision_time_ms` | On `use_hint` / `dismiss_hint`: time from the nudge appearing to the click |
| `session_id`, `timestamp` | Context |

## G4: accept, override or ignore

Every proposal has clear buttons, and the choice is logged as `human_action`:

| Where | Buttons |
| --- | --- |
| Brainstorming prompts | "What do you want to do?" **✓ Accept** / **✎ Override** / **✕ Ignore** |
| AI hints (right column) | **✓ Accept** / **✕ Ignore**, inside the hint bubble |
| Methodology check (AI off) | **✓ Accept** / **✕ Ignore** |

- **Accept** uses the AI text as it is. For a hint or a methodology statement, it is
  kept in the right column rather than added to the notebook.
- **Override** (prompts only) opens an inline editor pre-filled with the AI text.
  **Apply my version** inserts the edited prompt; **Cancel** closes the editor without
  logging anything.
- **Ignore** leaves the proposal out. It replaces the former Reject button.

Decisions in `decisions.jsonl` (`source` = `hint`, `prompt_bank` or `methodology_check`)
have these extra fields:

| Field | Meaning |
| --- | --- |
| `ai_text` | The text the AI proposed |
| `final_text` | What was used: the AI text on accept, the user's version on override, `null` on ignore |
| `edit_similarity` | On override only: how close the user's version is to the AI text, from 0 to 1 (1 = unchanged, `difflib` ratio) |

Hint decisions are also logged in `events.jsonl` as `use_hint` / `dismiss_hint`, with
`human_action`, for the G3 timing analysis.

`explanation_variant` is planned but not logged yet.

## Measurements notebook

`analysis/measurements.ipynb` reads both logs. It is not part of the app.

- **Part G2 : scope/non-goals** (AI on only): acceptance rate by confidence level;
  appropriate, over- and under-reliance; reliability diagrams with ECE;
  high-confidence errors; decision times.
- **Part G3 : Adjust timing to context**: when help is shown, by trigger and kind; the
  timeline of a trial; reaction time to nudges; the nudge use rate by AI confidence; and
  the **uplift**:
  - decision time Δ = H − H+AI on seeded statements, with a bootstrap 95 % CI;
  - accuracy of H, AI alone (accept if confidence > 50) and H+AI;
  - **Gain = acc(H+AI) − max(acc(H), acc(AI))**, plus an order check for statements
    judged in both conditions.
- **Part G4 : ** the accept / override / ignore mix by source and by AI confidence level;
  actions compared with ground truth (including the corrective-override rate); how much
  users change the AI text; and decision time by action. G2 and G3 compare accept with
  ignore only, and overrides are analysed here.

To run it:

```bash
cd streamlit_app
pip install -r analysis/requirements.txt
jupyter notebook analysis/measurements.ipynb
```

To preview every chart before you have real data, set `USE_DEMO_DATA = True` in the
first cell.

## Model fallback behavior

`call_gemini()` tries the last successful model first, followed by the
configured primary model and the fallback models. The selected model is stored
in `st.session_state.last_model`.

HTTP/API errors with codes 400, 401, or 403 are raised immediately. Other
errors cause the next candidate model to be tried. If every candidate fails,
the last error is raised.

## Security and privacy considerations

- Keep API keys in ignored `.env` files or Streamlit Secrets.
- Do not put Gemini keys in `src/` or other browser-delivered code.
- Notebook contents and project context are sent to Gemini when an AI feature
  is invoked.
- The application has no explicit redaction or anonymization layer.
- Do not enter confidential or personal information unless the deployment and
  data-processing requirements have been reviewed.

## Code navigation

- Start the application in `streamlit_app/app.py` with `main()`.
- Inspect `init_state()` for session-state initialization.
- Inspect `render_sidebar()`, `render_overview()`, and
  `render_notebook()` for the main UI.
- Inspect `render_hint_panel()` for the right-column AI hints and `render_methodology_check()`
  for the AI-off condition.
- Inspect `render_prompt_bank()` and `render_idea_landscape()` for ideation.
- Inspect `ai.py` for all Gemini calls and response parsing.
- Inspect `notes_markdown()` for the export format.
- Inspect `telemetry.py` for confidence levels, decision and event logging, trials, and
  idle detection; `render_hint_panel()` and `render_methodology_check()` in `app.py` for G3;
  `SEEDED_SUGGESTIONS` / `SEEDED_PROMPTS` in `app.py` for the planted test items.

## Dependencies

The application uses:

- `streamlit` for the UI and session state;
- `google-genai` for the Gemini API;
- `python-dotenv` for loading the root `.env` file.
