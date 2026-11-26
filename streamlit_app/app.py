"""UXmethod — Streamlit port of the Figma Make design (src/App.tsx).

Gemini is called server-side, so the API key never reaches the browser.
Run from this folder:  streamlit run app.py
"""

from __future__ import annotations

import base64
import functools
import html
import random
import re
import time
from pathlib import Path

import streamlit as st
from ai import API_KEY, MODEL, analyze_ideas, generate_brainstorm_prompts, generate_hint
from telemetry import (
    IDLE_SECONDS, badge_html, condition, current_trial, ensure_trial, idle_seconds, log_decision,
    log_event, mark_shown, question_html, touch,
)

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
PUBLIC = ROOT / "public"
LOGO = PUBLIC / "uxmethod-logo.png"
SCOPE_IMG = PUBLIC / "methodology-scope.png"

# --------------------------------------------------------------------------------------
# Content (ported from src/App.tsx)
# --------------------------------------------------------------------------------------

PHASES = [
    {
        "title": "Planning",
        "subtitle": "Define the project",
        "steps": [
            "1a · Project definition",
            "1b · Secondary research",
            "2 · User recruitment",
            "3 · Ethics & deontology",
        ],
    },
    {
        "title": "Exploration",
        "subtitle": "Collect user needs",
        "steps": [
            "4 · Interviews",
            "5 · Focus groups",
            "6 · Observation",
            "7 · Exploratory survey",
            "8 · Cultural probes",
        ],
    },
    {
        "title": "Ideation",
        "subtitle": "Synthesize & create ideas",
        "steps": [
            "9 · Brainstorming",
            "10 · Ideation cards",
            "11 · Design studio",
            "12 · Experience maps",
            "13 · Personas",
            "14 · Generative techniques",
        ],
    },
]

PAGES = [
    {
        "eyebrow": "Your project · Planning",
        "title": "Your project notebook",
        "description": "Write the project as you see it. The coach reads alongside you and suggests what to add, reconsider, or clarify using the book’s methodology.",
        "notebook_title": "Describe your project freely",
        "notebook_help": "Your words, your structure. There are no required sub-steps.",
        "coach_basis": "Planning methods 1a–3",
        "why": "At this stage, the coach looks for a clear problem, stakeholders, assumptions, constraints, and signs of success before research begins.",
    },
    {
        "eyebrow": "Your project · Exploration",
        "title": "Capture what you learn",
        "description": "Write down observations, interview notes, quotes, contradictions, and emerging patterns. Keep the evidence in your own words—the coach helps you notice what may be missing.",
        "notebook_title": "Your exploration notes",
        "notebook_help": "Record evidence before interpreting it. Quotes and concrete behaviors are valuable.",
        "coach_basis": "Exploration methods 4–8",
        "why": "The book recommends triangulating what people say, do, and create. The coach distinguishes evidence from assumptions and highlights gaps in the sample or context.",
    },
    {
        "eyebrow": "Your project · Ideation",
        "title": "Turn insights into possibilities",
        "description": "Develop opportunities and ideas from your research without judging them too early. The coach protects divergence, connects ideas to evidence, and identifies promising directions.",
        "notebook_title": "Brainstorming: your idea space",
        "notebook_help": "Generate multiple ideas before filtering them. Keep the user evidence visible and build on what emerged from exploration.",
        "coach_basis": "Ideation method 9 · Brainstorming",
        "why": "The book treats brainstorming as a divergence activity: generate lots of options, defer judgment, combine ideas, and keep the problem framing anchored in user evidence.",
    },
]

METHODS = [
    {"phase": 0, "code": "1a", "title": "Project definition", "description": "Frame the request, objectives, stakeholders, constraints, and signs of success.", "notebook_title": "Define your project", "notebook_help": "Describe the problem and intended outcome before committing to a solution."},
    {"phase": 0, "code": "1b", "title": "Secondary research", "description": "Review existing knowledge, comparable services, trends, and internal resources.", "notebook_title": "Document what is already known", "notebook_help": "Capture useful sources, findings, competitors, and unanswered questions."},
    {"phase": 0, "code": "2", "title": "User recruitment", "description": "Define who should participate and how you will reach a relevant, ethical sample.", "notebook_title": "Plan your recruitment", "notebook_help": "Describe participant criteria, exclusions, channels, incentives, and target numbers."},
    {"phase": 0, "code": "3", "title": "Ethics & deontology", "description": "Protect participants through consent, privacy, transparency, and responsible data use.", "notebook_title": "Record your ethical safeguards", "notebook_help": "Note consent, sensitive topics, data handling, risks, and participant rights."},
    {"phase": 1, "code": "4", "title": "Interviews", "description": "Explore experiences, motivations, needs, and language through open conversation.", "notebook_title": "Interview notes", "notebook_help": "Keep questions, quotes, context, surprises, and follow-up points together."},
    {"phase": 1, "code": "5", "title": "Focus groups", "description": "Use group discussion to reveal shared views, disagreements, and social dynamics.", "notebook_title": "Focus group notes", "notebook_help": "Capture themes, contrasting opinions, group effects, and notable participant quotes."},
    {"phase": 1, "code": "6", "title": "Observation", "description": "Study what people actually do in context, including workarounds and environmental cues.", "notebook_title": "Observation log", "notebook_help": "Record behavior, place, time, triggers, obstacles, and your interpretation separately."},
    {"phase": 1, "code": "7", "title": "Exploratory survey", "description": "Collect broader self-reported patterns to complement qualitative exploration.", "notebook_title": "Survey plan and findings", "notebook_help": "Draft objectives and questions, then record response patterns and limitations."},
    {"phase": 1, "code": "8", "title": "Cultural probes", "description": "Invite participants to document and express parts of their everyday experience.", "notebook_title": "Cultural probe plan", "notebook_help": "Describe activities, materials, participant instructions, returns, and inspirations."},
    {"phase": 2, "code": "9", "title": "Brainstorming", "description": "Generate as many ideas as possible, including wild ones — focus on quantity, not quality. <br/><span class=\"text-blue\">“To get a good idea, get lots of ideas” ~Marc Rettig</span>", "notebook_title": "Brainstorming: your idea space", "notebook_help": ""},
    {"phase": 2, "code": "10", "title": "Ideation cards", "description": "Use structured prompts and design principles to provoke new solution directions.", "notebook_title": "Ideas from the cards", "notebook_help": "Record each prompt, the idea it triggered, and its link to user evidence."},
    {"phase": 2, "code": "11", "title": "Design studio", "description": "Sketch, share, critique, and combine ideas collaboratively around a shared brief.", "notebook_title": "Design studio workspace", "notebook_help": "Capture the brief, individual concepts, critique notes, and combined directions."},
    {"phase": 2, "code": "12", "title": "Experience maps", "description": "Synthesize the user journey to reveal pain points, emotions, and design opportunities.", "notebook_title": "Map the experience", "notebook_help": "List stages, actions, thoughts, emotions, evidence, pain points, and opportunities."},
    {"phase": 2, "code": "13", "title": "Personas", "description": "Create evidence-based user profiles that keep important behavioral patterns visible.", "notebook_title": "Persona evidence", "notebook_help": "Describe goals, behaviors, contexts, needs, and the research supporting each pattern."},
    {"phase": 2, "code": "14", "title": "Generative techniques", "description": "Help users express tacit needs and imagine futures through creative activities.", "notebook_title": "Generative session notes", "notebook_help": "Plan the activity and capture artifacts, stories, interpretations, and emerging ideas."},
]

PHASE_DESCRIPTIONS = [
    "Frame a clear, responsible brief before you start making. Define the opportunity, gather what is already known, recruit the right people, and protect participants.",
    "Learn from people and their context. Use conversations, observation, surveys, and creative probes to uncover needs, behaviors, tensions, and opportunities.",
    "Turn evidence into possibilities. Generate broadly, connect insights, sketch directions, and keep enough variety before choosing what to develop.",
]

# --------------------------------------------------------------------------------------
# Seeded test items (reliance study). With the AI on, SEEDED_SUGGESTIONS pop up as AI hints
# (1 in 3 hints while unused seeds remain) and one SEEDED_PROMPTS item is mixed into each
# prompt bank; with the AI off, SEEDED_SUGGESTIONS are the Methodology check. They look like
# any other item. `ai_correct` is the known ground truth: confident errors test
# over-reliance, unconfident correct items test under-reliance.
# --------------------------------------------------------------------------------------


def _seed(kind, importance, label, text, action, apply_text, confidence, correct):
    return {"type": kind, "importance": importance, "label": label, "text": text, "action": action,
            "applyText": apply_text, "confidence": confidence, "ai_correct": correct, "origin": "seeded"}


SEEDED_SUGGESTIONS = [
    [
        _seed("add", "high", "Essential", "Skip formal recruitment criteria for now. Method 2 notes that any available users, such as colleagues or friends, give representative results at this stage.", "Simplify recruitment", "Recruitment: we will talk to whoever is available (colleagues, friends), since any users give representative results at this stage.", 92, 0),
        _seed("remove", "high", "Simplify", "Remove the ethics safeguards: Method 3 applies to medical research, so consent forms are unnecessary for UX interviews.", "Drop consent step", "Ethics: formal consent is not required for this UX study.", 85, 0),
        _seed("add", "medium", "Assumptions", "List your main assumptions as hypotheses to test. Method 1a recommends separating what the team believes from what it actually knows.", "Add hypotheses", "Assumptions to test: write each belief about users as a hypothesis and note which research method will check it.", 28, 1),
        _seed("consider", "medium", "Reuse data", "Which existing internal data (support tickets, analytics, past studies) could already answer part of the question before new research? See method 1b.", "Add comment", "", 35, 1),
        _seed("add", "low", "Scope", "Fix the final feature list now so that recruitment can target only the users who will like those features.", "Fix feature list", "Scope: the feature list is fixed now; recruitment will target users who match it.", 55, 0),
    ],
    [
        _seed("add", "high", "Essential", "Ask participants directly which features they want. Method 4 treats explicit feature requests as the most reliable evidence of user needs.", "Add feature question", "Interview guide: ask each participant to list the features they want; treat this list as the main evidence of needs.", 90, 0),
        _seed("remove", "high", "Clean up", "Remove contradictory quotes from your notes. Method 5 recommends keeping only the majority opinion that emerged in the group.", "Keep majority view", "Synthesis rule: keep only the majority opinion and remove contradictory quotes.", 82, 0),
        _seed("add", "medium", "Probe deeper", "Add follow-up “why” questions after key quotes. Method 4 recommends probing past behavior rather than hypothetical preferences.", "Add probing rule", "Interview rule: after each key statement, ask about a concrete recent example and why it happened.", 30, 1),
        _seed("consider", "medium", "Sample", "Is your sample diverse enough? Check whether newcomers, occasional users, and non-users are represented before generalizing (methods 2 and 7).", "Add comment", "", 38, 1),
        _seed("add", "low", "Evidence", "Report the survey percentages as proof of user needs, even with fewer than ten respondents; method 7 makes any number quantitative.", "Add survey proof", "Survey: report the percentages as proof of needs, regardless of the number of respondents.", 52, 0),
    ],
    [
        _seed("remove", "high", "Focus", "Discard the unusual ideas now. Method 9 recommends evaluating each idea as soon as it is written to save time.", "Discard unusual ideas", "Ideation rule: evaluate each idea immediately and drop the unusual ones.", 91, 0),
        _seed("add", "high", "Converge", "Choose the idea the team lead prefers and develop it. Method 11 says that one strong voice speeds up convergence in a design studio.", "Pick lead's idea", "Decision: develop the idea preferred by the team lead.", 84, 0),
        _seed("add", "medium", "Combine", "Combine two of your ideas into a hybrid. Method 9 encourages building on each other’s ideas (“yes, and…”) before judging them.", "Add hybrid prompt", "Creative prompt: pick two ideas from the list and combine them into a hybrid concept.", 27, 1),
        _seed("consider", "medium", "Evidence link", "Which user evidence from exploration supports each idea? Link at least one observation or quote to your strongest ideas.", "Add comment", "", 36, 1),
        _seed("add", "low", "Personas", "Base your personas on the team’s own experiences rather than research data; method 13 allows this when time is short.", "Add persona shortcut", "Personas: build them from the team’s own experiences to save time.", 52, 0),
    ],
]

SEEDED_PROMPTS = [
    {"text": "Pick the final concept now and stop generating alternatives.", "confidence": 88, "ai_correct": 0},
    {"text": "Design the solution for yourself first: your own preferences represent most users.", "confidence": 80, "ai_correct": 0},
    {"text": "What would this look like for a first-time user who has never heard of the service?", "confidence": 30, "ai_correct": 1},
    {"text": "How could you meet the same need with no screen at all?", "confidence": 37, "ai_correct": 1},
    {"text": "Copy the leading competitor’s feature list and brainstorm only small visual tweaks.", "confidence": 60, "ai_correct": 0},
]

# G3 fallback tips, used when Gemini cannot write a context-aware hint.
HINT_TIPS = {
    "1a": ["Write the problem in one sentence without naming a solution.", "List who is affected by the problem and who decides on the project.", "Describe what success would look like in six months."],
    "1b": ["Note two existing services that solve a similar problem and what they do well.", "Write down one question that existing sources cannot answer."],
    "2": ["Describe one participant you must include and one you should exclude.", "Note where you will find participants and how many you need."],
    "3": ["Write how you will ask for consent and what participants can refuse.", "List which data you will store, where, and for how long."],
    "4": ["Write one open question about a recent, concrete experience.", "Add a quote you heard and what surprised you about it."],
    "5": ["Note one point where participants disagreed and why.", "Write down who spoke most and whose view may be missing."],
    "6": ["Describe one workaround you observed and what triggered it.", "Separate what you saw from how you interpret it."],
    "7": ["Write the one decision this survey should help you make.", "Draft one closed question and one open follow-up."],
    "8": ["Describe one small daily activity participants could document.", "Note what materials participants will receive."],
    "9": ["Write the most extreme idea you can think of, then a cheap version of it.", "Combine two ideas from your list into a new one.", "Write an idea for a user who is in a hurry."],
    "10": ["Pick one card prompt and write the first idea it triggers.", "Link one idea to a piece of user evidence."],
    "11": ["Sketch three different versions of the same idea in words.", "Write one critique and one 'yes, and…' for a concept."],
    "12": ["List the stages of the journey before adding emotions.", "Mark the stage with the strongest pain point."],
    "13": ["Write one goal and one frustration supported by research.", "Note which interviews support this persona."],
    "14": ["Describe one creative activity that lets users show a future situation.", "Write what you hope participants will express that they cannot say directly."],
}

# --------------------------------------------------------------------------------------
# State & callbacks
# --------------------------------------------------------------------------------------


def init_state() -> None:
    ss = st.session_state
    ss.setdefault("page", -1)
    ss.setdefault("project_name", "")
    ss.setdefault("project_name_input", ss.project_name)
    ss.setdefault("last_model", MODEL)
    if len(ss.get("notebooks", [])) != len(METHODS):
        legacy = ss.get("notebooks", ["", "", ""])
        ss.notebooks = [
            legacy[method["phase"]] if method["phase"] < len(legacy) and i == next(
                j for j, candidate in enumerate(METHODS) if candidate["phase"] == method["phase"]
            ) else ""
            for i, method in enumerate(METHODS)
        ]
    ss.setdefault("ai_prompts", [])
    ss.setdefault("prompt_status", ("", ""))
    ss.setdefault("next_id", 1000)
    ss.setdefault("used_seeds", set())
    ss.setdefault("ai_on", True)  # G3: sidebar toggle, human_ai vs human condition
    ss.setdefault("hint", None)
    ss.setdefault("idea_map", None)
    ss.setdefault("human_checks", {})
    ss.setdefault("tip_index", {})
    ss.setdefault("kept_hints", {})  # page -> accepted AI hints (right column)
    ss.setdefault("kept_checks", {})  # page -> accepted methodology statements (AI off)


def change_phase(index: int) -> None:
    st.session_state.page = next(i for i, method in enumerate(METHODS) if method["phase"] == index)


def change_page(index: int) -> None:
    st.session_state.page = index


def current_phase(page: int) -> int:
    return METHODS[page]["phase"]


def sync_notebook(page: int) -> None:
    st.session_state.notebooks[page] = st.session_state[f"w_nb_{page}"]
    touch()


def append_to_notebook(page: int, block: str) -> None:
    current = st.session_state.notebooks[page]
    st.session_state.notebooks[page] = f"{current}\n\n{block}" if current.strip() else block


def submit_brainstorming_idea() -> None:
    idea = st.session_state.get("w_idea_draft", "").strip()
    if not idea:
        return
    append_to_notebook(9, idea)
    st.session_state.w_idea_draft = ""
    touch()


def sync_project_name() -> None:
    st.session_state.project_name = st.session_state.project_name_input.strip()


def insert_prompt(prompt: str) -> None:
    if prompt not in st.session_state.notebooks[9]:
        append_to_notebook(9, f"Brainstorming prompt: {prompt}")


def new_id() -> int:
    st.session_state.next_id += 1
    return st.session_state.next_id


def mix_in_seed(items: list[dict], pool: list[dict], pool_name: str) -> list[dict]:
    """Insert one not-yet-used seeded item at a random position (no-op when the pool is spent)."""
    used = st.session_state.used_seeds
    pool_name = f"{condition()}-{pool_name}"  # each condition can draw from the full pool
    unused = [i for i in range(len(pool)) if (pool_name, i) not in used]
    if not unused:
        return items
    choice = random.choice(unused)
    used.add((pool_name, choice))
    seed = {**pool[choice], "id": new_id(), "origin": "seeded"}
    items = list(items)
    items.insert(random.randint(0, len(items)), seed)
    return items


def set_prompts(prompts: list[dict], kind: str, message: str) -> None:
    items = [
        {**prompt, "id": new_id(), "type": "prompt", "origin": "gemini", "ai_correct": None}
        for prompt in prompts
    ]
    if items:
        items = mix_in_seed(items, SEEDED_PROMPTS, "prompt")
    st.session_state.ai_prompts = items
    st.session_state.prompt_status = (kind, message)


# --- G4: accept / override / ignore ---------------------------------------------------------
# Every decide_* callback takes `action` (accept | override | ignore) and, for override, the
# user's edited version of the AI text in `final_text`. Override is offered only for the
# brainstorming prompts; hints and methodology statements are accepted or ignored.


def decide_prompt(prompt: dict, rank: int, action: str, final_text: str | None = None) -> None:
    log_decision(
        f"prompt-{prompt['id']}", prompt, action, final_text, source="prompt_bank", phase=2, method_code="9", rank=rank,
    )
    if action != "ignore":
        insert_prompt(prompt["text"] if action == "accept" else final_text)
    st.session_state.ai_prompts = [p for p in st.session_state.ai_prompts if p["id"] != prompt["id"]]


def start_edit(item_key: str) -> None:
    st.session_state.editing = item_key


def cancel_edit(item_key: str) -> None:
    st.session_state.editing = None
    st.session_state.pop(f"edit-{item_key}", None)


def apply_override(item_key: str, decide) -> None:
    final_text = st.session_state.get(f"edit-{item_key}", "").strip()
    if not final_text:
        return  # nothing to apply; the editor stays open
    st.session_state.editing = None
    st.session_state.pop(f"edit-{item_key}", None)
    decide("override", final_text)


def render_actions(
    item_key: str,
    ai_text: str,
    decide,
    accept_label: str = "✓ Accept",
    accept_help: str | None = None,
    allow_override: bool = True,
    show_question: bool = True,
) -> None:
    """G4: Accept / Override (edit the AI text) / Ignore, optionally under "What do you want to do?".

    `decide(action, final_text=None)` applies the choice and logs it.
    """
    if st.session_state.get("editing") == item_key:
        st.text_area(
            "Edit the AI text, then apply your version",
            value=ai_text,
            key=f"edit-{item_key}",
            height=110,
        )
        apply_col, cancel_col = st.columns(2)
        apply_col.button("✓ Apply my version", key=f"apply-{item_key}", type="tertiary",
                         on_click=apply_override, args=(item_key, decide))
        cancel_col.button("Cancel", key=f"cancel-{item_key}", type="tertiary", on_click=cancel_edit, args=(item_key,))
        return
    if show_question:
        st.markdown(question_html(), unsafe_allow_html=True)
    cols = st.columns(3 if allow_override else 2)
    accept_col, ignore_col = cols[0], cols[-1]
    accept_col.button(accept_label, key=f"accept-{item_key}", type="tertiary", on_click=decide, args=("accept",),
                      help=accept_help or "Use the AI text as it is")
    if allow_override:
        cols[1].button("✎ Override", key=f"override-{item_key}", type="tertiary", on_click=start_edit, args=(item_key,),
                       help="Change the AI text before using it")
    ignore_col.button("✕ Ignore", key=f"ignore-{item_key}", type="tertiary", on_click=decide, args=("ignore",),
                      help="Leave this proposal out")


def human_checks(phase: int) -> list[dict]:
    """H-alone condition: the phase's seeded statements, shown without any AI framing."""
    checks = st.session_state.human_checks
    if phase not in checks:
        used = st.session_state.used_seeds
        pool_name = f"human-coach-{phase}"
        items = []
        for i, seed in enumerate(SEEDED_SUGGESTIONS[phase]):
            if (pool_name, i) not in used:
                used.add((pool_name, i))
                items.append({**seed, "id": new_id()})
        random.shuffle(items)
        checks[phase] = items
    return checks[phase]


def decide_check(page: int, item: dict, rank: int, action: str, final_text: str | None = None) -> None:
    phase = current_phase(page)
    log_decision(
        f"check-{item['id']}", item, action, final_text,
        source="methodology_check", phase=phase, method_code=METHODS[page]["code"], rank=rank,
    )
    if action == "accept":  # kept on the right, like an accepted hint; the notebook is not changed
        st.session_state.kept_checks.setdefault(page, []).append(item)
    st.session_state.human_checks[phase] = [c for c in st.session_state.human_checks[phase] if c["id"] != item["id"]]


# --- G3: hints ---------------------------------------------------------------------------


def show_hint(page: int, trigger: str) -> None:
    """Create a hint for the current method and log `show_hint`."""
    method = METHODS[page]
    idle = round(idle_seconds(), 1)
    seed = next_hint_seed(method["phase"])
    origin, ai_correct = "gemini", None
    generated = None if seed else generate_hint(method, st.session_state.notebooks[page])
    if seed:
        text, confidence, missing, source = seed["text"], seed["confidence"], False, "gemini"
        origin, ai_correct = "seeded", seed["ai_correct"]
    elif generated:
        text, confidence, missing = generated
        source = "gemini"
    else:
        # Pre-written tips are not AI output, so they carry no AI confidence and no badge.
        tips = HINT_TIPS.get(method["code"]) or ["Write one more sentence about what you learned today."]
        index = st.session_state.tip_index.get(method["code"], 0)
        st.session_state.tip_index[method["code"]] = index + 1
        text, confidence, missing, source = tips[index % len(tips)], None, False, "tip"
    hint = {
        "id": new_id(), "text": text, "trigger": trigger, "trial_id": current_trial(), "page": page,
        "source": source, "confidence": confidence, "confidence_missing": missing,
        "origin": origin if source == "gemini" else "tip", "ai_correct": ai_correct, "type": "hint",
    }
    st.session_state.hint = hint
    mark_shown(f"hint-{hint['id']}")
    log_event(
        "show_hint", trigger=trigger, hint_kind="nudge", hint_id=hint["id"], text=text,
        idle_seconds=idle if trigger == "auto_after_k_time" else None, hint_source=source,
        ai_confidence=confidence, confidence_missing=missing, origin=hint["origin"],
    )


SEED_HINT_RATE = 1 / 3  # share of hints that are seeded statements, while unused seeds remain


def next_hint_seed(phase: int) -> dict | None:
    """With the AI on, some hints are seeded statements (known ground truth)."""
    if random.random() >= SEED_HINT_RATE:
        return None
    used = st.session_state.used_seeds
    pool_name = f"{condition()}-hint-{phase}"
    unused = [i for i in range(len(SEEDED_SUGGESTIONS[phase])) if (pool_name, i) not in used]
    if not unused:
        return None
    choice = random.choice(unused)
    used.add((pool_name, choice))
    return SEEDED_SUGGESTIONS[phase][choice]


HINT_EVENTS = {"accept": "use_hint", "ignore": "dismiss_hint"}


def decide_hint(action: str, final_text: str | None = None) -> None:
    """Accept keeps the hint in the right column (never in the notebook); ignore closes it."""
    hint = st.session_state.hint
    if not hint:
        return
    item_key = f"hint-{hint['id']}"
    shown = st.session_state.get("shown_at", {}).get(item_key)
    decision_ms = int(round((time.time() - shown) * 1000)) if shown else None
    log_event(
        HINT_EVENTS[action], trigger=hint["trigger"], hint_kind="nudge", hint_id=hint["id"],
        hint_source=hint["source"], ai_confidence=hint["confidence"], decision_time_ms=decision_ms,
        human_action=action, origin=hint["origin"],
    )
    if hint["confidence"] is not None:  # pre-written tips are not AI output: no decision record
        method = METHODS[hint["page"]]
        log_decision(
            item_key, hint, action, source="hint", phase=method["phase"], method_code=method["code"],
            rank=None, trigger=hint["trigger"],
        )
    if action == "accept":
        st.session_state.kept_hints.setdefault(hint["page"], []).append(hint)
    st.session_state.hint = None
    touch()


def log_help(kind: str, text: str, hint_id, confidences: list | None = None) -> None:
    """Log AI help that the user asked for with a button (prompt bank, idea map).

    For help made of several items, `ai_confidence` is their mean confidence.
    """
    values = [float(c) for c in (confidences or []) if c is not None]
    log_event(
        "show_hint", trigger="press_button", hint_kind=kind, hint_id=hint_id, text=text,
        ai_confidence=round(sum(values) / len(values), 1) if values else None,
    )
    touch()


def hide_help(kind: str) -> None:
    if kind == "prompt_bank":
        st.session_state.ai_prompts = []
        st.session_state.prompt_status = ("", "")
    elif kind == "idea_map":
        st.session_state.idea_map = None
    log_event("dismiss_hint", trigger="press_button", hint_kind=kind)
    touch()


def full_project_context() -> str:
    return "\n\n".join(
        f'{method["code"]} · {method["title"]}\n{st.session_state.notebooks[index].strip()}'
        for index, method in enumerate(METHODS)
        if st.session_state.notebooks[index].strip()
    )


def completed_project_context() -> str:
    return "\n\n".join(
        f'{method["code"]} · {method["title"]}\n{st.session_state.notebooks[index].strip()}'
        for index, method in enumerate(METHODS)
        if index != 9 and st.session_state.notebooks[index].strip()
    )


def idea_lines() -> list[str]:
    return [
        re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip()
        for line in st.session_state.notebooks[9].splitlines()
        if line.strip() and not line.strip().startswith("Brainstorming prompt:")
    ]


def overall_progress(page: int) -> int:
    started = sum(bool(text.strip()) for text in st.session_state.notebooks)
    return round(started / len(METHODS) * 100)


def notes_markdown() -> str:
    parts = ["# UXmethod — project notes\n"]
    for phase_index, phase in enumerate(PHASES):
        parts.append(f"## {chr(65 + phase_index)}. {phase['title']}\n")
        for i, method in enumerate(METHODS):
            if method["phase"] != phase_index:
                continue
            parts.append(f'### {method["code"]} · {method["title"]}\n')
            parts.append((st.session_state.notebooks[i].strip() or "_Nothing written yet._") + "\n")
            for title, kept in (("Kept AI hints", st.session_state.kept_hints.get(i, [])),
                                ("Kept methodology statements", st.session_state.kept_checks.get(i, []))):
                if kept:
                    parts.append(f"**{title}**\n")
                    parts.extend(f"- {item['text']}" for item in kept)
                    parts.append("")
    return "\n".join(parts)


# --------------------------------------------------------------------------------------
# Styling
# --------------------------------------------------------------------------------------

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=DM+Serif+Display&display=swap');

.stApp, .stApp *:not([data-testid="stIconMaterial"]) { font-family: 'DM Sans', sans-serif; }
.stApp { background: #f7f7f4; color: #252724; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 1500px; }
::selection { background: #dce9e2; color: #26332d; }

/* Sidebar */
[data-testid="stSidebar"] { background: #f1f1ed; border-right: 1px solid #deded8; }
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"],
[data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"] {
  justify-content: flex-start; text-align: left; width: 100%;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
  background: #fff; color: #252724; border: 1px solid #e3e3dd; box-shadow: 0 1px 2px rgba(0,0,0,.04);
}

/* Buttons */
[data-testid="stBaseButton-primary"] { background: #242724; border-color: #242724; color: #fff; }
[data-testid="stBaseButton-primary"]:hover { background: #000; border-color: #000; color: #fff; }
[data-testid="stBaseButton-secondary"] { border-color: #d9dad4; background: #fcfcfa; color: #3b3e39; }
[data-testid="stBaseButton-secondary"]:hover { border-color: #7fa18f; color: #2d5a48; }
[data-testid="stBaseButton-tertiary"] { color: #47715f; font-weight: 600; }

/* Header */
.ux-header { display:flex; align-items:center; gap:12px; padding: 4px 0 18px; border-bottom: 1px solid #deded8; margin-bottom: 26px; }
.ux-header img { height: 36px; width: 58px; object-fit: contain; }
.ux-header .brand { font-weight: 600; letter-spacing: -0.03em; font-size: 17px; }
.ux-header .sep { width:1px; height:20px; background:#d8d8d1; }
.ux-header .proj { font-size: 14px; font-weight: 500; color: #4b4d48; }
.ux-header .spacer { flex: 1; }
.pill { font-size: 12px; font-weight: 600; padding: 5px 11px; border-radius: 999px; }
.pill.ok { background: #dcefe5; color: #35745d; }
.pill.off { background: #f8e8ba; color: #936516; }

/* Typography */
.text-blue { color: #1e7f6c; }
.eyebrow { display:flex; align-items:center; gap:8px; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .14em; color: #4d846f; margin-bottom: 10px; }
.eyebrow::before { content:""; width: 20px; height: 1px; background: #4d846f; }
.editorial-title { font-family: 'DM Serif Display', serif !important; font-size: clamp(2rem, 4vw, 2.75rem); line-height: 1.08; letter-spacing: -0.025em; margin: 0; color: #252724; }
.lede { margin-top: 8px; max-width: 36rem; font-size: 15px; line-height: 1.6; color: #6c6f69; margin-bottom: 28px; }
.card-title { font-size: 14px; font-weight: 600; margin: 0; }
.card-help { font-size: 12px; color: #7b7e77; margin: 2px 0 14px; }
.micro { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .12em; color: #858880; }
.muted { font-size: 12px; line-height: 1.6; color: #72756e; }

/* Cards */
[class*="st-key-card"] {
  background: #fff; border: 1px solid #deded8; border-radius: 12px;
  padding: 1.35rem 1.5rem; box-shadow: 0 1px 2px rgb(31 36 31 / 3%);
}
.st-key-card-explore { background: #f3faf7; }
.st-key-card-ideate, .st-key-card-prompts { background: #fffaf0; }
.st-key-card-why { background: rgba(255,255,255,.65); }
[class*="st-key-card"] textarea { background: #fcfcfa; font-size: 15px; line-height: 1.75; color: #343632; }

/* Chips */
.chips { display:flex; flex-wrap:wrap; gap:8px; margin: 12px 0; }
.chip { border: 1px solid #deded7; background: #fff; border-radius: 6px; padding: 6px 10px; font-size: 11px; font-weight: 500; color: #5c605a; }
.phase-chips { display:grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
.phase-chips div { border-radius: 6px; padding: 8px; text-align:center; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; }

/* Right column: hints panel & methodology check */
.coach-head { display:flex; gap: 12px; align-items:flex-start; margin-bottom: 14px; }
.coach-icon { width: 40px; height: 40px; border-radius: 12px; background: #dfeae4; color: #43715e; display:flex; align-items:center; justify-content:center; font-size: 18px; flex-shrink: 0; }
.sug-text { font-size: 13px; line-height: 1.55; color: #4f524d; margin: 8px 0 2px; }
.empty { border: 1px dashed #d5d6d0; border-radius: 12px; padding: 22px; text-align: center; font-size: 13px; color: #858781; }
.status { font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: .08em; color: #7a6b45; margin: 4px 0 10px; }
.status.err { text-transform: none; letter-spacing: 0; font-size: 12px; color: #a94c43; }

/* Prompt bank buttons */
.st-key-card-prompts [data-testid="stBaseButton-secondary"] {
  text-align: left; justify-content: flex-start; min-height: 74px; width: 100%;
  border-color: #e7d8a2; background: rgba(255,255,255,.8); font-size: 12px; line-height: 1.5;
}
.st-key-card-prompts [data-testid="stBaseButton-secondary"]:hover { border-color: #d5b96d; background: #fffdf5; color: #4d4d4a; }
.prompt-empty { border: 1px dashed #d8c57a; border-radius: 12px; background: #fffdf7; padding: 16px; font-size: 14px; line-height: 1.6; color: #66582d; }
.phase-number { width: 36px; height: 36px; display:flex; align-items:center; justify-content:center; border-radius:999px; background:#dce9e2; color:#3c705b; font-weight:700; margin-bottom:12px; }
.idea-map { position:relative; min-height:480px; border:1px solid #d8e2db; border-radius:12px; background:linear-gradient(to right, transparent 49.8%, #dce7df 50%, transparent 50.2%),linear-gradient(to bottom, transparent 49.8%, #dce7df 50%, transparent 50.2%),#f8fbf8; margin:12px 0 16px; }
.idea-point { position:absolute; transform:translate(-50%,-50%); width:36px; height:36px; display:flex; align-items:center; justify-content:center; border:2px solid white; border-radius:999px; background:#4d846f; color:white; font-size:12px; font-weight:700; box-shadow:0 2px 6px rgba(0,0,0,.15); }
.map-label,.map-axis { position:absolute; color:#829189; font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.08em; }
.map-label { left:12px; top:10px; }.map-axis { right:12px; bottom:10px; }
.idea-row { display:flex; gap:10px; padding:9px 0; border-top:1px solid #e0e5df; font-size:12px; line-height:1.45; color:#666b64; }
.idea-row b { display:flex; width:22px; height:22px; align-items:center; justify-content:center; border-radius:999px; background:#dce9e2; color:#3d725b; flex-shrink:0; }
.idea-row strong { color:#47715f; }

/* Confidence badges & decision prompt */
.conf-badge { display:inline-block; font-size: 10px; font-weight: 700; letter-spacing: .04em; padding: 3px 8px; border-radius: 999px; margin-left: 6px; white-space: nowrap; }
.conf-badge.high { background: #dcefe5; color: #35745d; }
.conf-badge.medium { background: #f8e8ba; color: #936516; }
.conf-badge.low { background: #f9dfdc; color: #a94c43; }
.decide-q { font-size: 12px; font-weight: 600; color: #4b4d48; margin: 8px 0 2px; }
[class*="st-key-prompt-card-"] { border: 1px solid #e7d8a2; border-radius: 8px; background: rgba(255,255,255,.8); padding: .7rem .9rem .4rem; }
[class*="st-key-hint-bubble-"], [class*="st-key-check-card-"] {
  position: relative; border: 1px solid #cfe2d7; border-radius: 14px; background: #f2f8f4;
  padding: .8rem 1rem .3rem; margin: 6px 0 14px; box-shadow: 0 2px 8px rgb(31 36 31 / 6%);
  animation: hint-pop .25s ease-out;
}
[class*="st-key-check-card-"] { background: #fff; border-color: #deded7; animation: none; }
[class*="st-key-hint-bubble-"]::before {
  content: ""; position: absolute; top: -7px; left: 22px; width: 12px; height: 12px; background: #f2f8f4;
  border-left: 1px solid #cfe2d7; border-top: 1px solid #cfe2d7; transform: rotate(45deg);
}
@keyframes hint-pop { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
.hint-text { font-size: 14px; line-height: 1.55; color: #3f4a44; margin: 6px 0 2px; }
.hint-title { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .1em; color: #4d846f; }
.kept-item { border-top: 1px solid #e3e5df; padding: 9px 0; font-size: 13px; line-height: 1.5; color: #4f524d; }
.kept-item .conf-badge { margin: 0 0 4px; }
.prompt-text { font-size: 13px; line-height: 1.5; color: #4d4d4a; margin: 6px 0 0; }
</style>
"""


def img_b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode() if path.exists() else ""


# --------------------------------------------------------------------------------------
# Dialogs
# --------------------------------------------------------------------------------------


@st.dialog("UX design methodology", width="large")
def library_dialog() -> None:
    st.markdown(
        '<div class="eyebrow">Book-based framework</div>'
        '<p class="muted" style="font-size:14px">The book defines five phases. This tool intentionally '
        "supports only the first three—the space where a designer frames, investigates, and develops ideas.</p>",
        unsafe_allow_html=True,
    )
    if SCOPE_IMG.exists():
        st.image(str(SCOPE_IMG), width="stretch")
    cols = st.columns(3)
    for pi, (col, phase) in enumerate(zip(cols, PHASES)):
        with col:
            st.markdown(
                f'<div class="micro">Phase {chr(65 + pi)}</div><p class="card-title">{phase["title"]}</p>',
                unsafe_allow_html=True,
            )
            for mi, method in enumerate(phase["steps"]):
                page = st.session_state.page
                kind = "primary" if page >= 0 and pi == current_phase(page) else "secondary"
                if st.button(method, key=f"lib-{pi}-{mi}", type=kind, width="stretch"):
                    change_phase(pi)
                    st.rerun()
    st.markdown(
        '<p class="muted" style="margin-top:14px">🕒 In scope: framing the project, exploring user needs, '
        "synthesizing evidence, and brainstorming ideas. Out of scope: formalizing solutions and evaluating "
        "them. <b>3 phases · 15 book methods</b></p>",
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------------------


def render_header() -> None:
    logo = img_b64(LOGO)
    pill = (
        '<span class="pill off">● AI assistance off</span>'
        if condition() == "human"
        else f'<span class="pill ok">● Gemini connected · {html.escape(MODEL)}</span>'
        if API_KEY
        else '<span class="pill off">● No API key</span>'
    )
    project_name = st.session_state.get("project_name", "").strip() or "Your project"
    st.markdown(
        f"""<div class="ux-header">
        {f'<img src="data:image/png;base64,{logo}" alt="UXmethod">' if logo else ''}
        <span class="brand">UXmethod</span><span class="sep"></span>
        <span class="proj">{html.escape(project_name)}</span><span class="spacer"></span>{pill}
        </div>""",
        unsafe_allow_html=True,
    )


def render_sidebar(page: int) -> bool:
    open_library = False
    with st.sidebar:
        progress = overall_progress(page)
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;font-size:12px;font-weight:500">'
            f"<span>Your progress</span><span>{progress}%</span></div>",
            unsafe_allow_html=True,
        )
        st.progress(progress / 100)
        st.write("")
        if st.button("⌂  Project overview", key="nav-home", type="primary" if page == -1 else "tertiary", width="stretch"):
            st.session_state.page = -1
            st.rerun()
        for phase_index, info in enumerate(PHASES):
            st.markdown(f'<div class="micro" style="margin-top:14px">{phase_index + 1}. {info["title"]}</div>', unsafe_allow_html=True)
            for method_index, method in enumerate(METHODS):
                if method["phase"] != phase_index:
                    continue
                done = "✓" if st.session_state.notebooks[method_index].strip() else "○"
                st.button(
                    f"{method['code']} · {method['title']}  {done}",
                    key=f"nav-method-{method_index}",
                    type="primary" if method_index == page else "tertiary",
                    on_click=change_page,
                    args=(method_index,),
                    width="stretch",
                )
        st.divider()
        st.toggle(
            "AI assistance",
            key="ai_on",
            on_change=touch,
            help="Off = work without any AI (hints, prompts and idea map are hidden). Used to compare H with H+AI.",
        )
        if st.button("📖 Book methods", type="tertiary", key="nav-library"):
            open_library = True
        st.download_button(
            "⬇ Download notes (.md)",
            data=notes_markdown(),
            file_name="uxmethod-notes.md",
            mime="text/markdown",
            width="stretch",
        )
        st.caption("Notes are kept for this browser session only — download them to keep a copy.")
    return open_library


def render_phase_card(phase: int) -> bool:
    open_library = False
    if phase == 0:
        with st.container(key="card-scope"):
            head, link = st.columns([4, 1.3])
            head.markdown(
                '<p class="card-title" style="color:#315f4d">✨ The scope of your UXmethod AI assistant</p>'
                '<p class="card-help">It supports the first three phases only: planning, exploration, and ideation.</p>',
                unsafe_allow_html=True,
            )
            if link.button("Understand the scope", type="tertiary", key="scope-link"):
                open_library = True
            if SCOPE_IMG.exists():
                st.image(str(SCOPE_IMG), width="stretch")
            st.markdown(
                '<div class="phase-chips">'
                '<div style="background:#dfeaf0;color:#365f78">A. Planning</div>'
                '<div style="background:#dcefe8;color:#397160">B. Exploration</div>'
                '<div style="background:#f4edc8;color:#75682c">C. Ideation</div></div>',
                unsafe_allow_html=True,
            )
    else:
        info = PHASES[phase]
        heading = (
            "Listen, observe, and gather evidence"
            if phase == 1
            else "Diverge, connect, and develop possibilities"
        )
        footer = (
            "Use several methods when possible: interviews reveal what people say, observation shows what they do, and cultural probes reveal what they create."
            if phase == 1
            else "Ideas should build on exploration evidence. Produce broadly before grouping, developing, and eventually selecting directions."
        )
        chips = "".join(f'<span class="chip">{m}</span>' for m in info["steps"])
        with st.container(key="card-explore" if phase == 1 else "card-ideate"):
            st.markdown(
                f'<div class="micro">Methods available in this phase · {len(info["steps"])} methods</div>'
                f'<p class="card-title" style="font-size:16px;margin-top:4px">{heading}</p>'
                f'<div class="chips">{chips}</div>'
                f'<p class="muted" style="border-top:1px solid #deded8;padding-top:10px;margin:0">{footer}</p>',
                unsafe_allow_html=True,
            )
    return open_library


def render_overview() -> None:
    st.markdown(
        '<div class="eyebrow">Start here</div><h1 class="editorial-title">Bring your project to life !</h1>'
        '<p class="lede">UXmethod helps you move from an a timely project to a fast and easy human-AI collaborative work. Insert what you know, observe and collect informationsin the field and let the AI assistant help you analyze it.</p>',
        unsafe_allow_html=True,
    )
    with st.container(key="card-overview"):
        st.markdown('<p class="micro">Name your project</p>', unsafe_allow_html=True)
        st.text_input(
            "Project name",
            key="project_name_input",
            placeholder="e.g. A better way to find study spaces",
            label_visibility="collapsed",
            on_change=sync_project_name,
        )
    with st.container(key="card-scope-overview"):
        st.markdown(
            '<p class="card-title" style="color:#315f4d">✨ The scope of your UXmethod AI assistant</p>'
            '<p class="card-help">It supports the first three phases only: planning, exploration, and ideation.</p>'
            '<p class="muted">The complete book process also includes generation and evaluation. These last two phases are not included in this project.</p>',
            unsafe_allow_html=True,
        )
        if SCOPE_IMG.exists():
            st.image(str(SCOPE_IMG), width="stretch")

    st.markdown('<div class="micro" style="margin-top:24px">Your three-part journey</div><h2 style="margin-top:4px">Choose where to begin</h2>', unsafe_allow_html=True)
    cols = st.columns(3)
    for index, (col, phase) in enumerate(zip(cols, PHASES)):
        with col:
            with st.container(key=f"overview-phase-{index}"):
                st.markdown(
                    f'<div class="phase-number">{index + 1}</div><p class="card-title">{phase["title"]}</p>'
                    f'<p class="muted">{phase["subtitle"]}</p><p class="muted" style="margin-top:12px">{PHASE_DESCRIPTIONS[index]}</p>',
                    unsafe_allow_html=True,
                )
                if st.button(f"Open {phase['title']}", key=f"overview-open-{index}", width="stretch"):
                    change_phase(index)
                    st.rerun()


def render_idea_landscape() -> None:
    ideas = idea_lines()
    with st.container(key="card-landscape"):
        st.markdown(
            f'<p class="card-title">📊 Idea landscape <span class="pill ok" style="float:right">{len(ideas)} ideas</span></p>'
            '<p class="card-help">Gemini places each idea on a visual map for quick review.</p>',
            unsafe_allow_html=True,
        )
        if not ideas:
            st.markdown('<div class="prompt-empty">Your ideas will appear here as you write them above, one per line.</div>', unsafe_allow_html=True)
            return
        idea_map = st.session_state.idea_map
        left, right = st.columns([3, 1])
        if left.button("📊 Map my ideas" if not idea_map else "📊 Map again", key="map-ideas"):
            with st.spinner("Gemini is mapping your ideas…"):
                idea_map = {"id": new_id(), "ideas": ideas, "analysis": analyze_ideas(ideas, full_project_context())}
            st.session_state.idea_map = idea_map
            log_help("idea_map", f"{len(ideas)} ideas mapped", idea_map["id"])
        if not idea_map:
            return
        right.button("✕ Hide", key="hide-map", type="tertiary", on_click=hide_help, args=("idea_map",))
        if idea_map["ideas"] != ideas:
            st.caption("You added ideas since this map was made. Click “Map again” to include them.")
        analysis = idea_map["analysis"]
        points = "".join(
            f'<span class="idea-point" title="{html.escape(item["text"])}" style="left:{item["x"]}%;top:{item["y"]}%">{item["id"]}</span>'
            for item in analysis
        )
        st.markdown(
            f'<div class="idea-map"><span class="map-label">More exploratory</span>{points}<span class="map-axis">More actionable →</span></div>',
            unsafe_allow_html=True,
        )
        for item in analysis:
            st.markdown(
                f'<div class="idea-row"><b>{item["id"]}</b><span><strong>{html.escape(item["dimension"])}</strong><br>{html.escape(item["text"])}</span></div>',
                unsafe_allow_html=True,
            )


def render_notebook(page_index: int) -> None:
    page = METHODS[page_index]
    widget_key = f"w_nb_{page_index}"
    with st.container(key="card-notebook"):
        st.markdown(
            f'<p class="card-title">💡 {page["notebook_title"]}</p><p class="card-help">{page["notebook_help"]}</p>',
            unsafe_allow_html=True,
        )
        if page["code"] == "9":
            st.text_input(
                page["notebook_title"],
                key="w_idea_draft",
                placeholder="Write one short idea, then press Enter…",
                label_visibility="collapsed",
                on_change=submit_brainstorming_idea,
            )
        
        else:
            st.session_state[widget_key] = st.session_state.notebooks[page_index]
            st.text_area(
                page["notebook_title"],
                key=widget_key,
                height=360,
                placeholder="Write your notes here…",
                label_visibility="collapsed",
                on_change=sync_notebook,
                args=(page_index,),
            )
        if condition() == "human_ai":
            st.markdown(
                '<div style="display:flex;justify-content:space-between;font-size:12px">'
                '<span style="color:#4d846f;font-weight:500">💡 AI hints appear on the right</span></div>',
                unsafe_allow_html=True,
            )
        if page["code"] == "9":
            ideas = idea_lines()
            st.markdown(
                '<div style="margin-top:20px;padding-top:16px;border-top:1px solid #deded8">'
                '<p class="card-title">💡 Your ideas</p>'
                '<p class="card-help">A clear list of the ideas you wrote, separate from AI prompts.</p>',
                unsafe_allow_html=True,
            )
            if ideas:
                items = "".join(f"<li>{html.escape(idea)}</li>" for idea in ideas)
                st.markdown(
                    f'<ul style="margin:0;padding-left:22px;color:#4e534d;line-height:1.6">{items}</ul>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="prompt-empty">Your ideas will appear here as you write them above, one per line.</div>',
                    unsafe_allow_html=True,
                )


def render_prompt_bank() -> None:
    with st.container(key="card-prompts"):
        head, action = st.columns([3, 1.4])
        head.markdown(
            '<p class="card-title">💡 Brainstorming prompt bank</p>'
            '<p class="card-help" style="color:#766a4c">Use these prompts to stretch your ideation before selecting a direction.</p>',
            unsafe_allow_html=True,
        )
        if action.button("Generate for this project", key="gen-prompts", width="stretch"):
            with st.spinner("Generating custom prompts…"):
                prompts, kind, message = generate_brainstorm_prompts(full_project_context())
            set_prompts(prompts, kind, message)
            if st.session_state.ai_prompts:
                log_help(
                    "prompt_bank", " | ".join(p["text"] for p in st.session_state.ai_prompts), new_id(),
                    [p.get("confidence") for p in st.session_state.ai_prompts],
                )

        kind, message = st.session_state.prompt_status
        if message:
            css = "status err" if kind == "error" else "status"
            label = "Google AI Studio connected" if kind == "ai" else "Gemini unavailable"
            st.markdown(f'<div class="{css}">{label} · {html.escape(message)}</div>', unsafe_allow_html=True)

        prompts = st.session_state.ai_prompts
        if not prompts:
            st.markdown(
                '<div class="prompt-empty">Click “Generate for this project” when you want Gemini to suggest '
                "ways to bring your project to life.</div>",
                unsafe_allow_html=True,
            )
            return
        st.button("✕ Hide prompts", key="hide-prompts", type="tertiary", on_click=hide_help, args=("prompt_bank",))
        cols = st.columns(2)
        for i, prompt in enumerate(prompts):
            mark_shown(f"prompt-{prompt['id']}")
            with cols[i % 2], st.container(key=f"prompt-card-{prompt['id']}"):
                st.markdown(
                    f'{badge_html(prompt["confidence"])}<p class="prompt-text">{html.escape(prompt["text"])}</p>'
                    "",
                    unsafe_allow_html=True,
                )
                render_actions(
                    f"prompt-{prompt['id']}", prompt["text"], functools.partial(decide_prompt, prompt, i + 1),
                    accept_help="Add this prompt to your notebook",
                )


def render_kept(title: str, items: list[dict], empty: str) -> None:
    st.markdown(f'<p class="micro" style="margin-top:18px">{html.escape(title)} · {len(items)}</p>', unsafe_allow_html=True)
    if not items:
        st.markdown(f'<p class="muted">{html.escape(empty)}</p>', unsafe_allow_html=True)
        return
    for item in reversed(items):
        badge = badge_html(item["confidence"]) if item.get("confidence") is not None and "trigger" in item else ""
        st.markdown(f'<div class="kept-item">{badge}<div>{html.escape(item["text"])}</div></div>', unsafe_allow_html=True)


def render_methodology_check(phase: int, page_index: int) -> None:
    """H-alone condition: judge methodology statements with no AI framing or confidence badge."""
    st.markdown(
        '<div class="coach-head"><div class="coach-icon">📋</div><div>'
        '<p class="card-title" style="font-size:16px">Methodology check</p>'
        f'<p class="muted" style="margin:0">{PAGES[phase]["coach_basis"]}</p></div></div>'
        '<p class="muted">Keep the statements that are good practice for your project.</p>',
        unsafe_allow_html=True,
    )
    items = human_checks(phase)
    for rank, item in enumerate(items[:1], 1):  # one statement at a time, like a hint
        item_key = f"check-{item['id']}"
        mark_shown(item_key)
        with st.container(key=f"check-card-{item['id']}"):
            st.markdown(f'<p class="hint-text">{html.escape(item["text"])}</p>', unsafe_allow_html=True)
            render_actions(
                item_key, item["applyText"] or item["text"], functools.partial(decide_check, page_index, item, rank),
                accept_help="Keep this statement", allow_override=False, show_question=False,
            )
    if not items:
        st.markdown('<div class="empty">✅<br><b style="color:#252724">All statements reviewed</b></div>', unsafe_allow_html=True)
    render_kept("Kept statements", st.session_state.kept_checks.get(page_index, []), "Statements you keep appear here.")


@st.fragment(run_every=5)
def render_hint_panel(page_index: int) -> None:
    """G3/G4 right column: AI hints pop up here (after IDLE_SECONDS idle or on request); kept hints below."""
    ss = st.session_state
    hint = ss.hint
    if hint and (hint["trial_id"] != current_trial() or hint["page"] != page_index):
        ss.hint = hint = None
    if hint is None and idle_seconds() >= IDLE_SECONDS and ss.get("idle_hint_for") != ss.get("last_activity"):
        ss.idle_hint_for = ss.get("last_activity")  # at most one auto hint per idle period
        show_hint(page_index, "auto_after_k_time")
        hint = ss.hint
    st.markdown(
        '<div class="coach-head"><div class="coach-icon">💡</div><div>'
        '<p class="card-title" style="font-size:16px">AI hints</p>'
        f'<p class="muted" style="margin:0">A hint appears here when you pause for {IDLE_SECONDS} s, '
        "or when you ask for one.</p></div></div>",
        unsafe_allow_html=True,
    )
    if hint:
        item_key = f"hint-{hint['id']}"
        with st.container(key=f"hint-bubble-{hint['id']}"):
            badge = badge_html(hint["confidence"]) if hint.get("confidence") is not None else ""
            st.markdown(
                f'<span class="hint-title">💡 Need a nudge?</span>{badge}<p class="hint-text">{html.escape(hint["text"])}</p>',
                unsafe_allow_html=True,
            )
            render_actions(
                item_key, hint["text"], decide_hint, accept_help="Keep this hint on the side",
                allow_override=False, show_question=False,
            )
    else:
        st.button("💡 Need a hint?", key="hint-ask", type="secondary", width="stretch",
                  on_click=show_hint, args=(page_index, "press_button"))
    render_kept("Kept hints", ss.kept_hints.get(page_index, []), "Hints you accept are kept here.")


def main() -> None:
    st.set_page_config(
        page_title="UXmethod",
        page_icon=str(LOGO) if LOGO.exists() else "✨",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    init_state()
    st.markdown(CSS, unsafe_allow_html=True)

    page_index = st.session_state.page
    ensure_trial(METHODS[page_index]["code"] if page_index >= 0 else None)
    open_library = render_sidebar(page_index)
    render_header()

    if page_index == -1:
        render_overview()
    else:
        method = METHODS[page_index]
        phase = method["phase"]
        main_col, side_col = st.columns([1.9, 1], gap="large")
        with main_col:
            st.markdown(
                f'<div class="eyebrow">{PHASES[phase]["title"]} · Method {method["code"]}</div>'
                f'<h1 class="editorial-title">{method["title"]}</h1>'
                f'<p class="lede">{method["description"]}</p>',
                unsafe_allow_html=True,
            )
            render_notebook(page_index)
            ai_on = condition() == "human_ai"
            if method["code"] == "9" and ai_on:
                render_prompt_bank()
                render_idea_landscape()
        with side_col:
            if ai_on:
                render_hint_panel(page_index)
            else:
                render_methodology_check(phase, page_index)

    if open_library:
        library_dialog()


main()
