"""Decision logging for the appropriate-reliance study.

Every AI proposal shown to the user (coach suggestions, brainstorming prompts) gets an
confidence level and, once the user accepts or rejects it, one JSON line in
``streamlit_app/logs/decisions.jsonl``. The log folder is git-ignored and never served by
Streamlit; it is analysed offline in ``analysis/reliance_analysis.ipynb``.
"""

from __future__ import annotations

import difflib
import html
import json
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

LOG_DIR = Path(__file__).resolve().parent / "logs"
LOG_FILE = LOG_DIR / "decisions.jsonl"
EVENTS_FILE = LOG_DIR / "events.jsonl"
IDLE_SECONDS = 30  # G3: auto hint after K seconds without user activity
_LOCK = threading.Lock()

LOW_MAX = 100 / 3  # confidence under 33.33 % -> low
HIGH_MIN = 200 / 3  # confidence over 66.66 % -> high
LABELS = {"low": "Low confidence", "medium": "Medium confidence", "high": "High confidence"}


def confidence_level(confidence: float) -> str:
    """Return the confidence level shown to the user: low, medium or high."""
    value = max(0.0, min(100.0, float(confidence)))
    if value < LOW_MAX:
        return "low"
    if value > HIGH_MIN:
        return "high"
    return "medium"


def badge_html(confidence: float) -> str:
    level = confidence_level(confidence)
    return (
        f'<span class="conf-badge {level}" title="How confident the AI is in this proposal">'
        f"● {LABELS[level]} · {float(confidence):.0f} %</span>"
    )


def _session_id() -> str:
    return st.session_state.setdefault("session_id", uuid.uuid4().hex)


def _append(path: Path, record: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with _LOCK, path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


# --- G3: conditions, trials, activity and help events ----------------------------------


def condition() -> str:
    """`human_ai` when the sidebar AI toggle is on, `human` otherwise."""
    return "human_ai" if st.session_state.get("ai_on", True) else "human"


def current_trial() -> str | None:
    return st.session_state.get("trial_id")


def ensure_trial(method_code: str | None) -> None:
    """Start a new trial whenever the method page or the condition changes."""
    signature = (method_code, condition())
    if st.session_state.get("trial_signature") == signature:
        return
    count = st.session_state.get("trial_count", 0) + 1
    st.session_state.trial_count = count
    st.session_state.trial_signature = signature
    st.session_state.trial_id = f"{_session_id()[:8]}-{count}"
    st.session_state.trial_method = method_code
    touch()
    if method_code is not None:
        log_event("trial_start")


def touch() -> None:
    """Record user activity (called from user callbacks only, never on plain reruns)."""
    st.session_state.last_activity = time.time()


def idle_seconds() -> float:
    return time.time() - st.session_state.setdefault("last_activity", time.time())


def log_event(event_type: str, **fields) -> None:
    record = {
        "timestamp": _now_iso(),
        "session_id": _session_id(),
        "trial_id": current_trial(),
        "condition": condition(),
        "method_code": st.session_state.get("trial_method"),
        "event_type": event_type,
        "trigger": None,
        "hint_kind": None,
        "hint_id": None,
        "idle_seconds": None,
        "text": None,
        "ai_confidence": None,
        **fields,
    }
    if record["ai_confidence"] is not None:
        record["ai_confidence_level"] = confidence_level(record["ai_confidence"])
    _append(EVENTS_FILE, record)


def mark_shown(item_key: str) -> None:
    """Remember when an item was first displayed (reruns do not reset it)."""
    st.session_state.setdefault("shown_at", {}).setdefault(item_key, time.time())


def already_decided(item_key: str) -> bool:
    return item_key in st.session_state.setdefault("decided", set())


ACTIONS = ("accept", "override", "ignore")  # G4: human_action values


def ai_text_of(item: dict) -> str:
    """The text the AI proposes to apply: applyText, or the item text when there is none."""
    return (item.get("applyText") or item.get("text") or "").strip()


def edit_similarity(ai_text: str, final_text: str) -> float:
    """0-1 similarity between the AI text and the user's version (1 = unchanged)."""
    return round(difflib.SequenceMatcher(None, ai_text or "", final_text or "").ratio(), 3)


def action_fields(ai_text: str, action: str, final_text: str | None) -> dict:
    """G4 fields shared by decisions and nudge events."""
    if action == "accept":
        final_text = ai_text
    elif action == "ignore":
        final_text = None
    return {
        "human_action": action,
        "ai_text": ai_text,
        "final_text": final_text,
        "edit_similarity": edit_similarity(ai_text, final_text) if action == "override" else None,
    }


def log_decision(item_key: str, item: dict, action: str, final_text: str | None = None, **context) -> None:
    """Append one decision record. Each item is logged at most once per session.

    `action` is accept, override (the user edited the AI text into `final_text`) or ignore.
    """
    assert action in ACTIONS, action
    decided = st.session_state.setdefault("decided", set())
    if item_key in decided:
        return
    decided.add(item_key)
    now = time.time()
    shown = st.session_state.setdefault("shown_at", {}).get(item_key, now)
    confidence = item.get("confidence", 50)
    record = {
        "timestamp": _now_iso(),
        "session_id": _session_id(),
        "trial_id": current_trial(),
        "condition": condition(),
        "item_id": item.get("id"),
        "origin": item.get("origin", "gemini"),
        "suggestion_type": item.get("type"),
        "importance": item.get("importance"),
        "text": item.get("text"),
        "model": st.session_state.get("last_model") if item.get("origin", "gemini") == "gemini" else None,
        "ai_confidence": confidence,
        "ai_confidence_level": confidence_level(confidence),
        **action_fields(ai_text_of(item), action, final_text),
        "decision_time_ms": int(round((now - shown) * 1000)),
        "ai_correct": item.get("ai_correct"),
        "confidence_missing": bool(item.get("confidence_missing", False)),
        **context,
    }
    _append(LOG_FILE, record)
    touch()


def question_html() -> str:
    return f'<p class="decide-q">{html.escape("What do you want to do?")}</p>'
