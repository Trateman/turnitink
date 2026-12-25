"""Citation exports from bibliographic details provided by the user."""

from dataclasses import asdict, dataclass
import json
import re
import unicodedata


@dataclass(frozen=True)
class Reference:
    key: str
    authors: tuple[str, ...]
    title: str
    year: str
    publication: str
    doi: str

    @property
    def citation(self):
        surnames = [author.split(",", 1)[0] for author in self.authors]
        if len(surnames) > 2:
            credit = f"{surnames[0]} et al."
        else:
            credit = " & ".join(surnames)
        return f"({credit}, {self.year or 'n.d.'})"


def make_reference(authors, title, year, publication, doi, used_keys):
    names = tuple(name.strip() for name in authors.split(";") if name.strip())
    title = title.strip()
    year = year.strip()
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", doi.strip(), flags=re.I)
    if not names or not title:
        raise ValueError("Enter at least one author and a title.")
    if year and not re.fullmatch(r"\d{4}", year, re.ASCII):
        raise ValueError("Enter a four-digit publication year, or leave it blank.")
    if doi and not re.fullmatch(r"10\.\d{4,9}/[^\s{}\\]+", doi, re.ASCII):
        raise ValueError("Enter a valid DOI or leave it blank.")
    surname = names[0].split(",", 1)[0].lower()
    ascii_name = unicodedata.normalize("NFKD", surname).encode("ascii", "ignore").decode()
    stem = (re.sub(r"[^a-z]", "", ascii_name) or "reference") + (year or "nd")
    key = stem
    ordinal = 2
    while key in used_keys:
        key = f"{stem}-{ordinal}"
        ordinal += 1
    return Reference(key, names, title, year, publication.strip(), doi)


_BIB_ESCAPES = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "&": r"\&",
    "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def export_bibtex(references):
    entries = []
    for ref in references:
        escaped_authors = " and ".join(
            _escape_bib(name) if "," in name else "{" + _escape_bib(name) + "}"
            for name in ref.authors
        )
        fields = {"title": ref.title, "year": ref.year, "journal": ref.publication, "doi": ref.doi}
        lines = [f"  author = {{{escaped_authors}}}"]
        lines.extend(f"  {field} = {{{_escape_bib(value)}}}" for field, value in fields.items() if value)
        kind = "article" if ref.publication else "misc"
        entries.append(f"@{kind}{{{ref.key},\n" + ",\n".join(lines) + "\n}")
    return "\n\n".join(entries) + "\n" if entries else ""


def _escape_bib(value):
    return "".join(_BIB_ESCAPES.get(char, char) for char in value)


def export_json(references):
    return json.dumps([asdict(ref) for ref in references], ensure_ascii=False, indent=2)


def citation_marker(reference: Reference, style: str = "author-date", number: int = 1) -> str:
    """Return an in-text marker built only from the supplied reference details."""
    style = style.strip().lower()
    if style in {"author-date", "author date"}:
        return reference.citation
    if style == "numbered":
        return f"[{number}]"
    if style == "latex":
        return rf"\cite{{{reference.key}}}"
    raise ValueError("Choose author-date, numbered, or LaTeX citation style.")


def _sentence_spans(text: str):
    from humanizer import _mask_abbrevs, _sentences, _unmask_abbrevs

    spans, cursor = [], 0
    for masked in _sentences(_mask_abbrevs(text)):
        sentence = _unmask_abbrevs(masked)
        start = text.find(sentence, cursor)
        if start < 0:
            continue
        end = start + len(sentence)
        spans.append((start, end, sentence))
        cursor = end
    return spans


def draft_sentences(text: str) -> list[str]:
    """Split a pasted draft into sentences without breaking common abbreviations."""
    return [sentence.strip() for _, _, sentence in _sentence_spans(text or "") if sentence.strip()]


def _append_citation(sentence: str, marker: str) -> str:
    stripped = sentence.rstrip()
    trailing = sentence[len(stripped):]
    if not stripped:
        return sentence
    if stripped.endswith(("...", "…")):
        return stripped + f" {marker}." + trailing
    if stripped.endswith((".", "!", "?")):
        return stripped[:-1].rstrip() + f" {marker}" + stripped[-1] + trailing
    if stripped.endswith(('"', "'", "”", "’", ")", "]")):
        return stripped + f" {marker}." + trailing
    return stripped + f" {marker}." + trailing


def insert_citation(text: str, reference: Reference, style: str = "author-date",
                    sentence_index: int = 0, number: int = 1):
    """Insert a marker before the final punctuation of one selected sentence.

    Returns (new_text, marker, inserted). If the marker already appears in that
    sentence, the text is returned unchanged and inserted is False.
    """
    spans = _sentence_spans(text or "")
    if not spans:
        raise ValueError("Paste a draft that contains at least one sentence.")
    if not 0 <= sentence_index < len(spans):
        raise ValueError("Choose a sentence from the draft.")
    marker = citation_marker(reference, style, number)
    start, end, sentence = spans[sentence_index]
    if marker in sentence:
        return text, marker, False
    revised = _append_citation(sentence, marker)
    return text[:start] + revised + text[end:], marker, True
