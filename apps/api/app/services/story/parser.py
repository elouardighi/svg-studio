"""Robust JSON extraction from LLM output."""
from __future__ import annotations

import json
import re


class JSONParseError(ValueError):
    pass


def _balanced_object(text: str) -> str | None:
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return None


def _strip_fences(text: str) -> str:
    text = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        return fence.group(1)
    return text


def parse_json(text: str) -> dict:
    if not text:
        raise JSONParseError("Empty model output")
    cleaned = _strip_fences(text)
    for candidate in (cleaned, _balanced_object(cleaned), _balanced_object(text)):
        if not candidate:
            continue
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue
    # Last resort: remove trailing commas, a common model error.
    candidate = _balanced_object(cleaned)
    if candidate:
        try:
            return json.loads(re.sub(r",\s*([}\]])", r"\1", candidate))
        except json.JSONDecodeError:
            pass
    raise JSONParseError(f"Could not parse JSON from model output: {text[:200]}")
