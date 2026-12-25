"""Estimate surface style traits from a short writing sample.

The result calibrates TurnitInk's style and tone controls. It does not clone a
writer's voice, identify an author, or predict detector results.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

from humanizer import CONTRACTIONS_EXPAND, _mask_abbrevs, _sentences, _unmask_abbrevs

_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*", re.UNICODE)
_CONTRACTIONS = {word.casefold() for word in CONTRACTIONS_EXPAND} | {
    "we'd", "they'd", "you'd", "i'd", "he'd", "she'd", "it'd",
    "we'll", "they'll", "you'll", "i'll", "he'll", "she'll", "it'll",
    "we've", "they've", "you've", "could've", "would've", "should've",
    "might've", "must've", "needn't", "daren't", "shan't",
}


@dataclass(frozen=True)
class VoiceMatch:
    style: str          # academic | conversational | casual
    tone: int           # recommended Tone strength (25–85)
    sentences: int
    words: int
    avg_sentence_length: float
    contraction_rate: float   # contractions per 100 words
    variation: float          # sentence-length standard deviation / mean
    split_from: int           # suggested minimum sentence length for splitting
    summary: str


def analyze_voice(text: str) -> VoiceMatch:
    """Measure sentence length, variation, and contraction rate of a sample."""
    body = (text or "").strip()
    if not body:
        raise ValueError("Paste a writing sample first.")
    sentences = [
        _unmask_abbrevs(sentence).strip()
        for sentence in _sentences(_mask_abbrevs(body))
        if _WORD.search(_unmask_abbrevs(sentence))
    ]
    words = _WORD.findall(body)
    if len(words) < 10:
        raise ValueError("Add at least 10 words so the sample is meaningful.")
    lengths = [len(_WORD.findall(sentence)) for sentence in sentences]
    average = statistics.mean(lengths) if lengths else len(words)
    spread = statistics.pstdev(lengths) if len(lengths) > 1 else 0.0
    variation = spread / average if average else 0.0
    contractions = sum(
        1 for word in words if word.casefold().replace("’", "'") in _CONTRACTIONS
    )
    contraction_rate = contractions * 100 / len(words)
    long_word_share = sum(1 for word in words if len(word) >= 8) / len(words)

    if contraction_rate >= 3.0 or (contraction_rate >= 1.5 and average < 14):
        style = "casual"
    elif contraction_rate <= 0.6 and average >= 18 and long_word_share >= 0.15:
        style = "academic"
    else:
        style = "conversational"

    tone = round(25 + min(40, contraction_rate * 10) + min(30, variation * 50))
    tone = max(25, min(85, tone))
    split_from = max(12, min(60, round(average * 1.8)))
    summary = (
        f"Matched {style.title()} style, Tone {tone} and Split from {split_from} words · "
        f"{average:.1f} words per sentence · "
        f"{contraction_rate:.1f} contractions per 100 words"
    )
    return VoiceMatch(
        style=style, tone=tone, sentences=len(sentences), words=len(words),
        avg_sentence_length=round(average, 1),
        contraction_rate=round(contraction_rate, 1),
        variation=round(variation, 2), split_from=split_from, summary=summary,
    )
