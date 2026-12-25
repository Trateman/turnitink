"""Draft diagnostics and revision markup. All offsets refer to the submitted text."""

import difflib
import html
import re
from collections import Counter
from itertools import zip_longest


def writing_report(text):
    from humanizer import _mask_abbrevs, _sentences, _unmask_abbrevs

    phrases = Counter()
    openings = Counter()
    long_sentences = []
    lengths = []
    for line in text.splitlines():
        for masked in _sentences(_mask_abbrevs(line)):
            sentence = _unmask_abbrevs(masked).strip()
            words = re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", sentence.casefold())
            if not words:
                continue
            lengths.append(len(sentence.split()))
            if lengths[-1] > 30:
                long_sentences.append(f"{lengths[-1]} words: {sentence}")
            if len(words) >= 2:
                openings[" ".join(words[:2])] += 1
            phrases.update(" ".join(group) for group in zip(words, words[1:], words[2:]))

    def frequent(counts):
        return [f"{count} × {phrase}" for phrase, count in counts.most_common(10) if count > 1]

    return {
        "Words": len(text.split()),
        "Sentences": len(lengths),
        "Average length": round(sum(lengths) / max(1, len(lengths)), 1),
        "Repeated openings": frequent(openings),
        "Repeated phrases": frequent(phrases),
        "Sentences over 30 words": long_sentences,
    }


def revision_diff(before, after):
    """Align corresponding lines once, including deleted words in the denominator."""
    removed = added = common = 0
    lines = []
    for original, revised in zip_longest(before.splitlines(), after.splitlines(), fillvalue=""):
        left, right = original.split(), revised.split()
        if left == right:
            lines.append(html.escape(revised))
            common += len(left)
            continue
        parts = []
        matcher = difflib.SequenceMatcher(None, left, right, autojunk=max(len(left), len(right)) > 1000)
        for tag, i, end_i, j, end_j in matcher.get_opcodes():
            if tag == "equal":
                common += end_i - i
                parts.append(html.escape(" ".join(right[j:end_j])))
                continue
            if i < end_i:
                removed += end_i - i
                parts.append('<del class="hl-del">' + html.escape(" ".join(left[i:end_i])) + "</del>")
            if j < end_j:
                added += end_j - j
                parts.append('<ins class="hl-add">' + html.escape(" ".join(right[j:end_j])) + "</ins>")
        lines.append(" ".join(parts))
    changed = max(removed, added)
    return "<br>".join(lines), round(100 * changed / max(1, common + changed), 1)
