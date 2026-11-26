"""Gemini integration for the canonical Streamlit UXmethod app."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def get_api_key() -> str | None:
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "VITE_GEMINI_API_KEY", "VITE_GOOGLE_API_KEY"):
        value = os.getenv(name)
        if value and value.strip() and value.strip() != "your-api-key-here":
            return value.strip()
    try:
        return st.secrets.get("GEMINI_API_KEY") or st.secrets.get("GOOGLE_API_KEY")
    except Exception:
        return None


API_KEY = get_api_key()
MODEL = os.getenv("GEMINI_MODEL") or os.getenv("VITE_GEMINI_MODEL") or "gemini-3.8-flash"
BACKUP_MODELS = [
    model for model in ("gemini-3.7-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite") if model != MODEL
]
@st.cache_resource(show_spinner=False)
def _client(api_key: str):
    from google import genai
    from google.genai import types

    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20_000))


def call_gemini(prompt: str, *, temperature: float, json_mode: bool = False) -> str:
    from google.genai import types

    config = types.GenerateContentConfig(
        temperature=temperature,
        response_mime_type="application/json" if json_mode else None,
    )
    last_model = st.session_state.get("last_model", MODEL)
    candidates = list(dict.fromkeys([last_model, MODEL, *BACKUP_MODELS]))
    last_error: Exception | None = None
    for model in candidates:
        try:
            response = _client(API_KEY).models.generate_content(
                model=model,
                contents=prompt,
                config=config,
            )
            st.session_state.last_model = model
            return response.text or ""
        except Exception as error:  # noqa: BLE001
            if getattr(error, "code", None) in (400, 401, 403):
                raise
            last_error = error
    raise last_error or RuntimeError("Gemini request failed.")


def short_error(error: Exception) -> str:
    message = str(error).replace("\n", " ")
    return message[:220] + ("…" if len(message) > 220 else "")


def parse_confidence(value) -> tuple[int, bool]:
    """Return (confidence 0-100, missing flag). Accepts ints, floats, "85", "85%" or 0-1 floats."""
    try:
        number = float(str(value).strip().rstrip("%"))
    except (TypeError, ValueError):
        return 50, True
    if 0 < number <= 1 and "." in str(value):
        number *= 100
    return int(round(max(0.0, min(100.0, number)))), False


def _parse_prompt_items(content: str) -> list[dict]:
    try:
        data = json.loads(content)
        if isinstance(data, dict):
            data = data.get("prompts") or next((value for value in data.values() if isinstance(value, list)), [])
        items = []
        for item in data if isinstance(data, list) else []:
            if isinstance(item, dict):
                text = str(item.get("text", "")).strip()
                confidence, missing = parse_confidence(item.get("confidence"))
            else:
                text, (confidence, missing) = str(item).strip(), (50, True)
            items.append({"text": text, "confidence": confidence, "confidence_missing": missing})
        return items
    except (ValueError, TypeError):
        return [
            {"text": re.sub(r"^[-*•\d\s.]+", "", line).strip(), "confidence": 50, "confidence_missing": True}
            for line in content.splitlines()
        ]


def generate_brainstorm_prompts(project_context: str) -> tuple[list[dict], str, str]:
    """Return prompts as dicts {text, confidence, confidence_missing}, a status kind and a message."""
    trimmed = project_context.strip()
    if not trimmed:
        return [], "ai", ""
    if not API_KEY:
        return [], "error", "Add a Gemini API key in Streamlit secrets to generate prompts."
    prompt = (
        "You are a UX ideation coach. Use every piece of the full project context below, including "
        "research notes and earlier decisions. Generate exactly 6 short, practical ideas for how to "
        "bring this project to life and open up directions for brainstorming. "
        'Return only valid JSON with this shape: {"prompts":[{"text":"...","confidence":0}]}. '
        '"text" is the prompt itself, no numbering and no markdown. "confidence" is an integer from 0 to 100: '
        "how confident you are that this prompt is relevant and useful for this specific project. Be calibrated: "
        "use lower values when the context is thin or the prompt is speculative.\n\nFull project context:\n"
        f"{trimmed}"
    )
    try:
        content = call_gemini(prompt, temperature=0.9, json_mode=True)
        prompts = [item for item in _parse_prompt_items(content) if len(item["text"]) > 12][:6]
        if prompts:
            return prompts, "ai", f"Generated by {st.session_state.get('last_model', MODEL)}"
        return [], "error", "Gemini returned no usable prompts."
    except Exception as error:  # noqa: BLE001
        return [], "error", f"Gemini error: {short_error(error)}"


def analyze_ideas(ideas: list[str], context: str) -> list[dict]:
    fallback = [
        {
            "id": index + 1,
            "text": text,
            "dimension": "Needs review",
            "x": 18 + ((index * 29) % 70),
            "y": 22 + ((index * 41) % 60),
        }
        for index, text in enumerate(ideas)
    ]
    if not API_KEY or not ideas:
        return fallback
    prompt = (
        'Place each numbered idea on a useful creative dimension based on the full project context. '
        'Return only valid JSON with this shape: {"ideas":[{"id":1,"dimension":"short label","x":0,"y":0}]}. '
        "Use x and y values from 0 to 100 and include every idea exactly once.\n\n"
        f"Full project context:\n{context}\n\nIdeas:\n"
        + "\n".join(f"{index + 1}. {idea}" for index, idea in enumerate(ideas))
    )
    try:
        data = json.loads(call_gemini(prompt, temperature=0.3, json_mode=True))
        results = {
            int(item["id"]): item
            for item in data.get("ideas", [])
            if isinstance(item, dict) and str(item.get("id", "")).isdigit()
        }
        return [
            {
                **item,
                "id": index + 1,
                "text": text,
                "dimension": str(results.get(index + 1, {}).get("dimension") or "Needs review"),
                "x": max(0, min(100, int(results.get(index + 1, {}).get("x", item["x"])))),
                "y": max(0, min(100, int(results.get(index + 1, {}).get("y", item["y"])))),
            }
            for index, (text, item) in enumerate(zip(ideas, fallback))
        ]
    except Exception:
        return fallback


def generate_hint(method: dict, notebook_text: str) -> tuple[str, int, bool] | None:
    """G3: one short, context-aware next step for the current method.

    Returns (text, confidence 0-100, confidence_missing), or None when Gemini is unavailable.
    """
    if not API_KEY:
        return None
    prompt = (
        "You are a UX methodology coach. The designer has paused while working on the method "
        f'"{method["code"]} · {method["title"]}" ({re.sub(r"<[^>]+>", "", method["description"])}).\n'
        "Write ONE short, concrete next step (maximum 30 words) that helps them continue, based on what "
        "they wrote so far. Do not repeat what is already there and do not invent research findings. "
        "Use the same language as the notebook.\n"
        'Return only valid JSON with this shape: {"hint": "...", "confidence": 0}. "confidence" is an integer '
        "from 0 to 100: how confident you are that this next step is correct and useful for this notebook. "
        "Be calibrated: use lower values when the notebook gives little to go on.\n\n"
        f"Notebook so far:\n{notebook_text.strip() or '(empty)'}"
    )
    try:
        raw = call_gemini(prompt, temperature=0.5, json_mode=True)
        try:
            data = json.loads(raw)
            text = str(data.get("hint", "") if isinstance(data, dict) else "").strip()
            confidence, missing = parse_confidence(data.get("confidence") if isinstance(data, dict) else None)
        except (ValueError, TypeError):
            text, (confidence, missing) = raw.strip(), (50, True)
        text = text.strip('"').strip()
        return (text.splitlines()[0][:300], confidence, missing) if text else None
    except Exception:  # noqa: BLE001
        return None
