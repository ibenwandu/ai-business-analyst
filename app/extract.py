"""Atomic claim extraction for interview answers.

A v0.1 deterministic extractor: one sentence or coordinated clause becomes one
claim. The LLM adapter can replace this later without changing the claim model.
"""
from __future__ import annotations

import re

_SPLIT = re.compile(r"(?<=[.!?])\s+|\s*;\s*|\s+(?:and then|then)\s+", re.IGNORECASE)
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s*")


def extract_claims(answer: str) -> list[str]:
    """Split an answer into atomic claim sentences, preserving meaning.

    Short fragments are kept only when they are substantive (>= 3 words).
    Empty or boilerplate-only answers return an empty list.
    """
    text = (answer or "").strip()
    if not text:
        return []
    parts = []
    for raw in _SPLIT.split(text):
        part = _BULLET.sub("", raw).strip(" \t\r\n-")
        part = re.sub(r"\s+", " ", part)
        if len(part.split()) >= 3:
            parts.append(part)
    return parts
