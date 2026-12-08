"""Shared surface normalization for retrieval and rule matching."""

import re

_ALIASES = (
    (r"\b(?:staff members?|staff|workers?)\b", "employees"),
    (r"\bfull[ -]time\b", "full-time"),
    (r"\bvacation leave\b", "annual leave"),
    (r"\b(?:are entitled to|get|receive|receives)\b", "receive"),
    (r"\b(?:are allowed to|can(?= claim\b))\b", "may"),
    (r"\b(?:are prohibited from|cannot|can't|may not)\b", "may not"),
    (r"\b(?:have to|are required to)\b", "must"),
    (r"^(?:an |a |the )", ""),
)
_TOKEN = re.compile(r"\d+(?:\.\d+)?|[a-z]+(?:-[a-z]+)*")


def normalize(text: str) -> str:
    text = re.sub(r"\s+", " ", text.lower().strip())
    text = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", text)
    for pattern, replacement in _ALIASES:
        text = re.sub(pattern, replacement, text)
    return text.rstrip(".!? ")


def terms(text: str) -> set[str]:
    return set(_TOKEN.findall(text))
