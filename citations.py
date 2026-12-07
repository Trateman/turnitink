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
