"""Import and normalise protected terms from the UI and uploaded JSON."""

from __future__ import annotations

import json

MAX_TERMS = 500
MAX_TERM_LENGTH = 120


def _clean(term: str) -> str:
    return " ".join(term.split()).strip()


def parse_protected_terms(blob: bytes) -> list[str]:
    """Read a JSON array, or an object with protected_terms/terms/protected."""
    if not blob:
        return []
    try:
        data = json.loads(blob.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Upload a valid UTF-8 JSON file.") from error
    if isinstance(data, dict):
        for key in ("protected_terms", "terms", "protected"):
            if key in data:
                data = data[key]
                break
        else:
            raise ValueError("JSON must be a list of terms or contain 'protected_terms'.")
    if not isinstance(data, list):
        raise ValueError("Protected terms must be a JSON list of strings.")
    terms, seen = [], set()
    for item in data:
        if not isinstance(item, str):
            raise ValueError("Every protected term must be a string.")
        term = _clean(item)
        if not term:
            continue
        if len(term) > MAX_TERM_LENGTH:
            raise ValueError(f"Keep each protected term to {MAX_TERM_LENGTH} characters or fewer.")
        key = term.casefold()
        if key not in seen:
            seen.add(key)
            terms.append(term)
    if len(terms) > MAX_TERMS:
        raise ValueError(f"Upload no more than {MAX_TERMS:,} protected terms.")
    return terms


def combine_protected_terms(text: str, uploaded=()):
    """Merge comma-separated and imported terms, removing case-insensitive duplicates."""
    terms, seen = [], set()
    for term in [*str(text or "").split(","), *uploaded]:
        cleaned = _clean(term)
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key not in seen:
            seen.add(key)
            terms.append(cleaned)
    return terms
