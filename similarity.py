"""Pairwise text-overlap diagnostics for two drafts.

Every measure describes surface text overlap between the two supplied texts.
These are not originality verdicts, authorship probabilities or Turnitin
similarity scores.
"""

from __future__ import annotations

import math
import re
import unicodedata
import zlib
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*", re.UNICODE)
_SPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class PassageMatch:
    text_a: str
    text_b: str
    words: int
    coverage: float  # percent of the shorter document's tokens


@dataclass(frozen=True)
class Comparison:
    words_a: int
    words_b: int
    vocabulary: float
    frequency: float
    five_gram: float | None
    winnowing: float | None
    tfidf: float
    lcs: float
    band: str
    matches: tuple[PassageMatch, ...]
    phrases: tuple[str, ...]


def _tokens(text: str) -> list[tuple[str, int, int]]:
    tokens = []
    for match in _WORD.finditer(text):
        token = unicodedata.normalize("NFKC", match.group()).casefold().replace("’", "'")
        tokens.append((token, match.start(), match.end()))
    return tokens


def _jaccard(left: set, right: set) -> float | None:
    union = left | right
    if not union:
        return None
    return len(left & right) / len(union)


def _ngram_set(tokens: list[str], size: int) -> set[tuple[str, ...]]:
    return {tuple(tokens[index:index + size]) for index in range(len(tokens) - size + 1)}


def _winnowing_fingerprints(tokens: list[str], size: int = 5, window: int = 4) -> set[int]:
    if len(tokens) < size:
        return set()
    hashes = [
        zlib.crc32(" ".join(tokens[index:index + size]).encode("utf-8"))
        for index in range(len(tokens) - size + 1)
    ]
    if len(hashes) <= window:
        return {min(hashes)}
    return {min(hashes[index:index + window]) for index in range(len(hashes) - window + 1)}


def _tfidf_cosine(left: Counter, right: Counter) -> float:
    document_frequency = Counter(term for counter in (left, right) for term in counter)
    inverse = {
        term: math.log((1 + 2) / (1 + frequency)) + 1
        for term, frequency in document_frequency.items()
    }

    def vector(counter):
        return {term: (1 + math.log(count)) * inverse[term] for term, count in counter.items()}

    a, b = vector(left), vector(right)
    dot = sum(value * b.get(term, 0.0) for term, value in a.items())
    magnitude = math.sqrt(sum(value * value for value in a.values())
                          * sum(value * value for value in b.values()))
    return dot / magnitude if magnitude else 0.0


def _lcs_length(left: list[str], right: list[str]) -> int:
    if not left or not right:
        return 0
    short, long = (left, right) if len(left) <= len(right) else (right, left)
    # Very long pairs use matching blocks to avoid quadratic worst-case runtime.
    if len(short) * len(long) > 4_000_000:
        matcher = SequenceMatcher(None, short, long, autojunk=False)
        return sum(block.size for block in matcher.get_matching_blocks())
    previous = [0] * (len(long) + 1)
    for item in short:
        current = [0] * (len(long) + 1)
        for index, other in enumerate(long, 1):
            if item == other:
                current[index] = previous[index - 1] + 1
            else:
                current[index] = max(previous[index], current[index - 1])
        previous = current
    return previous[-1]


def _excerpt(text: str, start: int, end: int, limit: int = 220) -> str:
    excerpt = _SPACE.sub(" ", text[start:end]).strip()
    return excerpt if len(excerpt) <= limit else excerpt[: limit - 1].rstrip() + "…"


def _passage_matches(a: str, b: str, tokens_a, tokens_b) -> tuple[PassageMatch, ...]:
    matcher = SequenceMatcher(
        None, [token for token, _, _ in tokens_a], [token for token, _, _ in tokens_b],
        autojunk=False,
    )
    shorter = max(1, min(len(tokens_a), len(tokens_b)))
    matches = []
    for block in matcher.get_matching_blocks():
        if block.size < 4:
            continue
        a_start, a_end = tokens_a[block.a][1], tokens_a[block.a + block.size - 1][2]
        b_start, b_end = tokens_b[block.b][1], tokens_b[block.b + block.size - 1][2]
        matches.append(PassageMatch(
            text_a=_excerpt(a, a_start, a_end),
            text_b=_excerpt(b, b_start, b_end),
            words=block.size,
            coverage=round(block.size * 100 / shorter, 1),
        ))
    matches.sort(key=lambda match: (-match.words, match.text_a))
    return tuple(matches[:10])


def _overlap_band(values) -> str:
    scores = [value for value in values if value is not None]
    if not scores:
        return "Not enough text"
    score = sum(scores) / len(scores)
    if score >= 0.75:
        return "High textual overlap"
    if score >= 0.35:
        return "Moderate textual overlap"
    if score > 0:
        return "Low textual overlap"
    return "No measurable overlap"


def compare_documents(a: str, b: str) -> Comparison | None:
    """Return overlap metrics for two passages, or None if either has no words."""
    tokens_a, tokens_b = _tokens(a), _tokens(b)
    if not tokens_a or not tokens_b:
        return None
    words_a = [token for token, _, _ in tokens_a]
    words_b = [token for token, _, _ in tokens_b]
    left, right = Counter(words_a), Counter(words_b)
    shared = left.keys() & right.keys()
    vocabulary = len(shared) / len(left.keys() | right.keys())
    magnitude = math.sqrt(sum(n * n for n in left.values()) * sum(n * n for n in right.values()))
    frequency = sum(left[word] * right[word] for word in shared) / magnitude

    five_left, five_right = _ngram_set(words_a, 5), _ngram_set(words_b, 5)
    five_gram = _jaccard(five_left, five_right) if five_left and five_right else None
    win_left, win_right = _winnowing_fingerprints(words_a), _winnowing_fingerprints(words_b)
    winnowing = _jaccard(win_left, win_right) if win_left and win_right else None
    tfidf = _tfidf_cosine(left, right)
    lcs = _lcs_length(words_a, words_b) / max(len(words_a), len(words_b))
    band = _overlap_band((five_gram, winnowing, tfidf, lcs))
    matches = _passage_matches(a, b, tokens_a, tokens_b)
    phrases = tuple(sorted(
        {" ".join(words_a[index:index + 5]) for index in range(len(words_a) - 4)}
        & {" ".join(words_b[index:index + 5]) for index in range(len(words_b) - 4)}
    )[:20])
    return Comparison(
        words_a=len(words_a), words_b=len(words_b),
        vocabulary=vocabulary, frequency=frequency, five_gram=five_gram,
        winnowing=winnowing, tfidf=tfidf, lcs=lcs, band=band,
        matches=matches, phrases=phrases,
    )


def report_text(a: str, b: str, comparison: Comparison | None, elapsed: float = 0.0) -> str:
    """Build a plain-text report for the comparison."""
    if comparison is None:
        return "TurnitInk pairwise text comparison\n\nEnter text in both documents to compare.\n"

    def pct(value):
        return "—" if value is None else f"{value:.1%}"

    lines = [
        "TurnitInk pairwise text comparison",
        "",
        f"Document A: {comparison.words_a:,} words",
        f"Document B: {comparison.words_b:,} words",
        f"Audit time: {elapsed:.2f}s",
        "",
        "Text-overlap measures",
        f"Shared vocabulary: {pct(comparison.vocabulary)}",
        f"Word-frequency cosine: {pct(comparison.frequency)}",
        f"5-gram overlap: {pct(comparison.five_gram)}",
        f"Winnowing fingerprint similarity: {pct(comparison.winnowing)}",
        f"TF-IDF cosine: {pct(comparison.tfidf)}",
        f"LCS match: {pct(comparison.lcs)}",
        f"Overlap band: {comparison.band}",
        "",
        "These measures describe surface text overlap between the two supplied texts. "
        "They are not an originality, plagiarism or authorship verdict.",
    ]
    if comparison.matches:
        lines.extend(["", "Matching passages"])
        for index, match in enumerate(comparison.matches, 1):
            lines.extend([
                f"{index}. {match.words} words · {match.coverage:.1f}% of shorter document",
                f"   A: {match.text_a}",
                f"   B: {match.text_b}",
                "",
            ])
    if comparison.phrases:
        lines.extend(["", "Matching 5-word phrases", *(f"- {phrase}" for phrase in comparison.phrases)])
    return "\n".join(lines).rstrip() + "\n"
