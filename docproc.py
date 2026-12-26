"""TurnitInk — document & batch-ZIP processing.

In-place humanization with structure preservation:

- Plain-text docs (.txt/.md/.markdown/.qmd/.rmd) — whole-text humanize, chunked.
- LaTeX (.tex) — prose humanized; \\commands, math ($...$, $$...$$) and
  environments preserved.
- Spreadsheets (.csv/.tsv/.tab/.psv, .xlsx/.xlsm/.xltm/.xltx) — cell-by-cell;
  formulas (=...) and numbers untouched, structure preserved.
- Word (.docx) — document text parts inspected and revised in place; reference
  lists are preserved in both careful and standard modes.
- Code (py/js/ts/java/c/cpp/go/rs/...) — only comments humanized; code untouched.
- ZIP — supported entries humanized in place; images, binaries and unknown
  types copied byte-for-byte, untouched.
"""

from __future__ import annotations

import csv
import io
import re
import tokenize
import zipfile
import zlib
from bisect import bisect_right
from dataclasses import dataclass, field
from difflib import SequenceMatcher

TEXT_EXTS = {"txt", "md", "markdown", "qmd", "rmd"}
TEX_EXTS = {"tex"}
SHEET_EXTS = {"csv", "tsv", "tab", "psv"}
XLSX_EXTS = {"xlsx", "xlsm", "xltx", "xltm"}
DOCX_EXTS = {"docx"}
CODE_EXTS = {
    "py", "pyw", "r", "c", "cpp", "cc", "cxx", "h", "hpp", "java", "cs",
    "js", "jsx", "ts", "tsx", "go", "rs", "php", "swift", "kt", "scala",
    "sh", "bash", "zsh", "ps1", "sql", "html", "css", "xml", "yaml", "yml",
    "toml",
}
SUPPORTED = TEXT_EXTS | TEX_EXTS | SHEET_EXTS | XLSX_EXTS | DOCX_EXTS | CODE_EXTS | {"zip"}

UPLOAD_TYPES = sorted(SUPPORTED)

_DELIMS = {"csv": ",", "tsv": "\t", "tab": "\t", "psv": "|"}

@dataclass
class WordCoverage:
    scanned: int = 0
    reviewed: int = 0
    revised: int = 0
    chunks: int = 0
    excluded: int = 0


@dataclass
class FileResult:
    name: str                       # display name ("batch.zip → docs/a.txt")
    data: bytes                     # rebuilt bytes (standalone files) or b""
    words: int = 0
    status: str = "Ready in ZIP"
    changes: int = 0
    preview_before: str = ""
    preview_after: str = ""
    untouched: bool = False
    output_name: str = ""
    coverage: dict[str, WordCoverage] = field(default_factory=dict)
    error: str = ""


def detect_format(name: str, blob: bytes) -> str:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if blob[:4] == b"PK\x03\x04" and ext not in XLSX_EXTS and ext not in DOCX_EXTS:
        return "ZIP archive"
    labels = {
        "docx": "DOCX", "zip": "ZIP archive", "tex": "LaTeX",
        "csv": "CSV", "tsv": "TSV", "tab": "TAB", "psv": "PSV",
        "xlsx": "Excel", "xlsm": "Excel", "xltx": "Excel", "xltm": "Excel",
        "md": "Markdown", "markdown": "Markdown", "qmd": "Quarto", "rmd": "R Markdown",
    }
    if ext in labels:
        return labels[ext]
    if ext in CODE_EXTS:
        return f"Code (.{ext})"
    if ext in TEXT_EXTS:
        return "Plain Text"
    return "Unknown (preserved untouched)"


def _ext(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _looks_prose(s: str) -> bool:
    return len(s.split()) >= 4 and sum(c.isalpha() for c in s) >= 10


def _revise_fragment(text, humanize, sink):
    body = text.strip()
    if not _looks_prose(body):
        return text
    revised, report = humanize(body)
    revised = revised.strip()
    if not body.endswith((".", "!", "?")) and revised.endswith("."):
        revised = revised[:-1]
    if not revised or revised == body:
        return text
    sink.append(report)
    left = len(text) - len(text.lstrip())
    return text[:left] + revised + text[left + len(body):]


_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_MD_PREFIX = re.compile(r"^ {0,3}(?:(?:#{1,6}|>|[-+*]|\d+[.)]) +)?")
_MD_STRUCTURE = re.compile(r"[`<>{}\[\]$*_|\\]|(?:https?://)|^ {0,3}(?:---|===|:::)")
_MD_RAW_HTML = re.compile(r"^\s*<(script|style|pre|code)(?:[\s>]|$)", re.I)


def _revise_markdown(text, humanize, sink):
    output = []
    fence = None
    html_end = None
    lines = text.splitlines(keepends=True)
    front_matter = bool(lines and lines[0].strip() == "---")
    for index, line in enumerate(lines):
        if front_matter:
            output.append(line)
            if index and line.strip() in {"---", "..."}:
                front_matter = False
            continue
        marker = _FENCE.match(line)
        if fence:
            output.append(line)
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not line[marker.end():].strip():
                fence = None
            continue
        if marker:
            fence = marker[1]
            output.append(line)
            continue
        if not html_end:
            tag = _MD_RAW_HTML.match(line)
            if tag or line.lstrip().startswith("<!--"):
                html_end = f"</{tag[1].lower()}>" if tag else "-->"
        if html_end:
            output.append(line)
            if html_end in line.lower():
                html_end = None
            continue
        prefix = _MD_PREFIX.match(line).group()
        body = line[len(prefix):]
        if line.startswith(("    ", "\t")) or _MD_STRUCTURE.search(body):
            output.append(line)
            continue
        output.append(prefix + _revise_fragment(body, humanize, sink))
    return "".join(output)


# ---------------------------------------------------------------------------
# Format handlers — each returns (new_bytes, words, preview_before, preview_after)
# ---------------------------------------------------------------------------

def _do_text(name: str, blob: bytes, humanize, sink, progress=None):
    encoding = "utf-8-sig" if blob.startswith(b"\xef\xbb\xbf") else "utf-8"
    text = blob.decode(encoding)
    before = text[:600]
    if _ext(name) == "txt":
        new = "".join(_revise_fragment(line, humanize, sink) for line in text.splitlines(keepends=True))
    else:
        new = _revise_markdown(text, humanize, sink)
    return new.encode(encoding), len(text.split()), before, new[:600]


_TEX_MASK = re.compile(
    r"\\begin\{(?P<opaque>verbatim\*?|lstlisting|minted|equation\*?|align\*?|"
    r"gather\*?|multline\*?|tabular\*?|thebibliography)\}.*?\\end\{(?P=opaque)\}|"
    r"\$\$.*?\$\$|(?<!\\)\$[^$\r\n]+\$|\\\[.*?\\\]|\\\(.*?\\\)|"
    r"\\verb\*?(?P<delimiter>[^\w\s])[^\r\n]*?(?P=delimiter)|"
    r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?(?:\{[^{}]*\})*|\\[^a-zA-Z]|%[^\r\n]*",
    re.DOTALL,
)


def _do_tex(name: str, blob: bytes, humanize, sink, progress=None):
    encoding = "utf-8-sig" if blob.startswith(b"\xef\xbb\xbf") else "utf-8"
    text = blob.decode(encoding)
    out = []
    cursor = 0
    for match in _TEX_MASK.finditer(text):
        out.extend((_revise_fragment(text[cursor:match.start()], humanize, sink), match[0]))
        cursor = match.end()
    out.append(_revise_fragment(text[cursor:], humanize, sink))
    new = "".join(out)
    return new.encode(encoding), len(text.split()), text[:600], new[:600]


def _do_sheet(name: str, blob: bytes, humanize, sink, progress=None):
    encoding = "utf-8-sig" if blob.startswith(b"\xef\xbb\xbf") else "utf-8"
    text = blob.decode(encoding)
    dialect = _DELIMS.get(_ext(name), ",")
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=dialect, strict=True))
    cells = [(r, c) for r, row in enumerate(rows) for c, v in enumerate(row)
             if _looks_prose(v) and not v.lstrip().startswith("=")]
    total = len(cells)
    for i, (r, c) in enumerate(cells):
        h, rep = humanize(rows[r][c])
        if h != rows[r][c]:
            sink.append(rep)
            rows[r][c] = h
        if progress:
            progress(i + 1, total)
    words = len(text.split())
    if not sink:
        return blob, words, text[:600], text[:600]
    newline = re.search(r"\r\n|\n|\r", text)
    line_ending = newline[0] if newline else "\n"
    buf = io.StringIO(newline="")
    csv.writer(buf, delimiter=dialect, lineterminator=line_ending).writerows(rows)
    revised = buf.getvalue()
    if not text.endswith(("\r", "\n")):
        revised = revised.removesuffix(line_ending)
    return revised.encode(encoding), words, text[:600], revised[:600]


def _do_xlsx(name: str, blob: bytes, humanize, sink, progress=None):
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(blob), rich_text=True, keep_vba=_ext(name) in {"xlsm", "xltm"})
    cells = []
    for ws in wb.worksheets:
        # iter_rows creates every missing cell in the bounding rectangle.
        # A distant formatted cell can otherwise exhaust memory on sparse sheets.
        for cell in ws._cells.values():
            if (isinstance(cell.value, str) and _looks_prose(cell.value)
                    and not cell.value.lstrip().startswith("=")):
                cells.append(cell)
    total = len(cells)
    words = sum(len(c.value.split()) for c in cells)
    before, after = [], []
    for i, cell in enumerate(cells):
        h, rep = humanize(cell.value)
        if h != cell.value:
            if len(before) < 5:
                label = f"{cell.parent.title}!{cell.coordinate}: "
                before.append(label + cell.value[:300])
                after.append(label + h[:300])
            sink.append(rep)
            cell.value = h
        if progress:
            progress(i + 1, total)
    if not sink:
        return blob, words, "", ""
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), words, "\n".join(before), "\n".join(after)


_WORD_CONTENT_TYPES = {
    f"application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml": label
    for kind, label in {
        "document.main": "Document body (including tables)",
        "header": "Headers",
        "footer": "Footers",
        "footnotes": "Footnotes",
        "endnotes": "Endnotes",
    }.items()
}
_WML = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_DIFF_TOKENS = re.compile(r"\w+|\s+|[^\w\s]")
_NUMBERS = re.compile(r"\d+(?:[.,]\d+)*")
_REFERENCES = re.compile(r"https?://[^\s<>]+|\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\[\d[0-9,;\s–-]*\]|\([^()\n]*\b(?:19|20)\d{2}[a-z]?\b[^()\n]*\)")
_BIBLIOGRAPHY_HEADING = re.compile(
    r"(?:\d+(?:\.\d+)*[.)]?\s+)?(?:references|bibliography|works cited|literature cited):?"
)


_WORD_IGNORED_CHILDREN = frozenset(_WML + tag for tag in (
    "proofErr", "bookmarkStart", "bookmarkEnd", "commentRangeStart", "commentRangeEnd",
    "permStart", "permEnd", "moveFromRangeStart", "moveFromRangeEnd",
    "moveToRangeStart", "moveToRangeEnd", "customXmlInsRangeStart", "customXmlInsRangeEnd",
    "customXmlDelRangeStart", "customXmlDelRangeEnd", "customXmlMoveFromRangeStart",
    "customXmlMoveFromRangeEnd", "customXmlMoveToRangeStart", "customXmlMoveToRangeEnd",
))
_WORD_IGNORED_RUN_CHILDREN = frozenset(_WML + tag for tag in (
    "lastRenderedPageBreak", "rPrChange",
))


def _word_groups(paragraph, field_depth):
    """Collect editable text spans without crossing fields, links, breaks or objects.

    Non-content markers (spell-check marks, bookmarks, comment ranges) and
    layout-only nodes (lastRenderedPageBreak) do not end a span, so a sentence
    split across formatting runs is reviewed as one piece of prose.
    """
    groups = []
    group = []
    for run in paragraph:
        if run.tag != _WML + "r":
            if run.tag in _WORD_IGNORED_CHILDREN:
                continue
            if group:
                groups.append(group)
                group = []
            continue
        properties = run.find(_WML + "rPr")
        hidden = properties is not None and properties.find(_WML + "vanish") is not None
        for node in run:
            if node.tag == _WML + "rPr":
                continue
            if node.tag in _WORD_IGNORED_RUN_CHILDREN:
                continue
            if node.tag == _WML + "t" and not field_depth and not hidden:
                if node.text:
                    group.append(node)
                continue
            if group:
                groups.append(group)
                group = []
            if node.tag == _WML + "fldChar":
                kind = node.get(_WML + "fldCharType")
                if kind == "begin":
                    field_depth += 1
                elif kind == "end":
                    field_depth = max(0, field_depth - 1)
    if group:
        groups.append(group)
    return groups, field_depth


def _word_chunks(text, max_words=300):
    """Yield bounded chunks, preferring sentence breaks and retaining separators."""
    words = list(re.finditer(r"\S+", text))
    if not words:
        yield text
        return
    start = index = 0
    while index + max_words < len(words):
        limit = index + max_words
        for boundary in range(limit, index + max_words // 2, -1):
            if words[boundary - 1].group().rstrip("\"'”’)]").endswith((".", "!", "?")):
                limit = boundary
                break
        end = words[limit].start()
        yield text[start:end]
        start, index = end, limit
    yield text[start:]


def _update_word_runs(nodes, before, after):
    """Keep unchanged text in its original styled run; edit only the text nodes."""
    old = _DIFF_TOKENS.findall(before)
    new = _DIFF_TOKENS.findall(after)
    old_offsets = [0]
    run_offsets = [0]
    for token in old:
        old_offsets.append(old_offsets[-1] + len(token))
    for node in nodes:
        run_offsets.append(run_offsets[-1] + len(node.text))

    output = [[] for _ in nodes]
    for op, i, j, start, end in SequenceMatcher(None, old, new).get_opcodes():
        left, right = old_offsets[i], old_offsets[j]
        run = min(bisect_right(run_offsets, left) - 1, len(nodes) - 1)
        if op == "equal":
            while left < right:
                stop = min(right, run_offsets[run + 1])
                output[run].append(before[left:stop])
                left = stop
                run += 1
        elif op != "delete":
            output[run].append("".join(new[start:end]))
    for node, pieces in zip(nodes, output):
        replacement = "".join(pieces)
        if replacement != node.text:
            node.text = replacement
            if replacement and (replacement[0].isspace() or replacement[-1].isspace()):
                node.set(_XML_SPACE, "preserve")


def _validate_docx_package(blob):
    """Fail closed if rebuilding a DOCX produced a damaged package."""
    from lxml import etree

    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        if archive.testzip() is not None:
            raise ValueError("revised Word package contains a damaged ZIP member")
        names = set(archive.namelist())
        required = {"[Content_Types].xml", "word/document.xml"}
        if not required.issubset(names):
            raise ValueError("revised Word package is missing required content")
        for name in names:
            if name.endswith((".xml", ".rels")):
                try:
                    etree.fromstring(archive.read(name))
                except (etree.XMLSyntaxError, KeyError) as exc:
                    raise ValueError(f"revised Word package has invalid XML: {name}") from exc


def _do_docx(name, blob, humanize, sink, progress=None, coverage=None, protect_bibliography=False):
    from docx.oxml import parse_xml
    from lxml.etree import tostring

    coverage = {} if coverage is None else coverage
    output = io.BytesIO()
    words = 0
    paragraphs = []
    roots = {}
    previews = []
    with zipfile.ZipFile(io.BytesIO(blob)) as source:
        manifest = parse_xml(source.read("[Content_Types].xml"))
        parts = [
            (entry.get("PartName").lstrip("/"), _WORD_CONTENT_TYPES[entry.get("ContentType")])
            for entry in manifest if entry.get("ContentType") in _WORD_CONTENT_TYPES
        ]
        if not any(label == "Document body (including tables)" for _, label in parts):
            raise ValueError("No Word document body found")
        for path, label in parts:
            root = roots[path] = parse_xml(source.read(path))
            counts = coverage.setdefault(label, WordCoverage())
            depth = 0
            in_bibliography = False
            for paragraph in root.iter(_WML + "p"):
                counts.scanned += 1
                groups, depth = _word_groups(paragraph, depth)
                group_texts = ["".join(node.text for node in nodes) for nodes in groups]
                words += sum(len(text.split()) for text in group_texts)
                if protect_bibliography:
                    title = re.sub(r"\s+", " ", " ".join(group_texts)).strip().lower()
                    style_node = paragraph.find(f"{_WML}pPr/{_WML}pStyle")
                    style = style_node.get(_WML + "val", "").lower() if style_node is not None else ""
                    bibliography_style = style.startswith(("bibliography", "references"))
                    if _BIBLIOGRAPHY_HEADING.fullmatch(title) or bibliography_style:
                        in_bibliography = True
                    elif (style.startswith(("heading", "title")) or
                          re.match(r"appendix(?:\s+[a-z\d])?(?:[:.\s]|$)", title)):
                        in_bibliography = False
                    if in_bibliography:
                        counts.excluded += 1
                        continue
                editable = []
                for nodes, text in zip(groups, group_texts):
                    chunks = list(_word_chunks(text))
                    if any(_eligible_word_chunk(chunk) for chunk in chunks):
                        editable.append((nodes, text, chunks))
                if editable:
                    paragraphs.append((path, counts, editable))
                else:
                    # The paragraph was still scanned. It contains only
                    # layout, fields, hidden/protected text, a heading, or
                    # too little prose to rewrite safely.
                    counts.excluded += 1

        changed_parts = set()
        total = sum(_eligible_word_chunk(chunk) for _, _, groups in paragraphs
                    for _, _, chunks in groups for chunk in chunks)
        done = 0
        if progress:
            progress(0, total)
        for path, counts, groups in paragraphs:
            counts.reviewed += 1
            revised = False
            for nodes, before, chunks in groups:
                rewritten = []
                for chunk in chunks:
                    previous = counts.chunks
                    rewritten.append(_review_word_chunk(chunk, humanize, sink, counts))
                    if counts.chunks != previous:
                        done += 1
                        if progress:
                            progress(done, total)
                after = "".join(rewritten)
                if before != after:
                    revised = True
                    _update_word_runs(nodes, before, after)
                    previews.append((before.strip()[:190], after.strip()[:190]))
            if revised:
                counts.revised += 1
                changed_parts.add(path)

        if not changed_parts:
            return blob, words, "", ""
        with zipfile.ZipFile(output, "w") as archive:
            archive.comment = source.comment
            for entry in source.infolist():
                data = (tostring(roots[entry.filename], encoding="UTF-8", xml_declaration=True)
                        if entry.filename in changed_parts else source.read(entry))
                archive.writestr(entry, data)
        rebuilt = output.getvalue()
        _validate_docx_package(rebuilt)

    examples = [previews[i] for i in sorted({0, len(previews) // 2, len(previews) - 1})]
    return rebuilt, words, "\n\n".join(p[0] for p in examples), "\n\n".join(p[1] for p in examples)


def _eligible_word_chunk(text):
    return len(re.findall(r"[^\W\d_]+", text)) >= 2


def _review_word_chunk(chunk, humanize, sink, counts):
    prose = chunk.strip()
    if not _eligible_word_chunk(prose):
        return chunk
    counts.chunks += 1
    revised, report = humanize(prose)
    revised = revised.strip()
    if not prose.endswith((".", "!", "?")) and revised.endswith("."):
        revised = revised[:-1]
    if (not revised or revised == prose or _NUMBERS.findall(prose) != _NUMBERS.findall(revised)
            or _REFERENCES.findall(prose) != _REFERENCES.findall(revised)):
        return chunk
    sink.append(report)
    left = len(chunk) - len(chunk.lstrip())
    return chunk[:left] + revised + chunk[left + len(prose):]


_COMMENT = re.compile(
    r"(?P<block>/\*|<!--)(?P<body>[^\r\n]*?)(?P<close>\*/|-->)|"
    r"(?P<line>//+|#+|--+)(?P<tail>[^\r\n]*)"
)
_CODE_DIRECTIVE = re.compile(
    r"^(?:[!@*#]|type\s*:|(?:noqa|fmt|pylint|ruff|pyright|mypy|eslint|tslint|"
    r"nosec|pragma|coding|shellcheck|region|endregion|go:|nolint|sourceMappingURL)\b)",
    re.IGNORECASE,
)


def revise_code_comments(name, text, humanize):
    """Edit lexer-identified prose comments, preserving all other source slices."""
    if _ext(name) in {"py", "pyw"}:
        offsets = [0, *(match.end() for match in re.finditer("\n", text))]
        try:
            tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        except (tokenize.TokenError, SyntaxError) as error:
            raise ValueError("Python source could not be tokenized safely") from error
        if any(token.type == tokenize.ERRORTOKEN for token in tokens):
            raise ValueError("Python source could not be tokenized safely")
        comments = ((offsets[token.start[0] - 1] + token.start[1], token.string)
                    for token in tokens if token.type == tokenize.COMMENT)
    else:
        from pygments.lexers import get_lexer_for_filename
        from pygments.token import Comment

        lexer = get_lexer_for_filename(name, text)
        comments = ((offset, value) for offset, kind, value in lexer.get_tokens_unprocessed(text)
                    if kind in Comment and kind not in Comment.Preproc and kind not in Comment.Hashbang)

    parts = []
    reports = []
    cursor = 0
    for offset, token in comments:
        comment = token.rstrip("\r\n")
        match = _COMMENT.fullmatch(comment)
        if not match or offset < cursor or text[offset:offset + len(token)] != token:
            continue
        group = "body" if match.group("block") else "tail"
        body = match[group]
        prose = body.strip()
        if not _looks_prose(prose) or _CODE_DIRECTIVE.match(prose):
            continue
        revised, report = humanize(prose)
        revised = revised.strip()
        close = match["close"]
        if (not revised or revised == prose or "\r" in revised or "\n" in revised
                or revised.endswith("\\") or (close and close in revised)
                or (close == "-->" and "--" in revised)):
            continue
        start = offset + match.start(group) + len(body) - len(body.lstrip())
        parts.extend((text[cursor:start], revised))
        cursor = start + len(prose)
        reports.append(report)
    parts.append(text[cursor:])
    return "".join(parts), reports


def _do_code(name: str, blob: bytes, humanize, sink, progress=None):
    encoding = "utf-8-sig" if blob.startswith(b"\xef\xbb\xbf") else "utf-8"
    if _ext(name) in {"py", "pyw"}:
        encoding = tokenize.detect_encoding(io.BytesIO(blob).readline)[0]
    text = blob.decode(encoding)
    revised, reports = revise_code_comments(name, text, humanize)
    sink.extend(reports)
    return revised.encode(encoding), len(text.split()), text[:600], revised[:600]


_HANDLERS = [
    (DOCX_EXTS, _do_docx),
    (XLSX_EXTS, _do_xlsx),
    (SHEET_EXTS, _do_sheet),
    (TEX_EXTS, _do_tex),
    (TEXT_EXTS, _do_text),
    (CODE_EXTS, _do_code),
]


def _handler_for(ext: str):
    for exts, fn in _HANDLERS:
        if ext in exts:
            return fn
    return None


def _archive_entries(blob):
    """Read a bounded archive before processing so a failure preserves it whole."""
    with zipfile.ZipFile(io.BytesIO(blob)) as source:
        entries = source.infolist()
        if len(entries) > 5000 or sum(entry.file_size for entry in entries) > 100 * 1024 * 1024:
            raise ValueError("ZIP exceeds 5,000 entries or 100 MiB uncompressed")
        names = set()
        files = set()
        directories = set()
        members = []
        for entry in entries:
            path = entry.filename.replace("\\", "/")
            pieces = path.rstrip("/").split("/")
            key = "/".join(pieces).casefold()
            if ("\x00" in entry.orig_filename or key in names
                    or any(part in {"", ".", ".."} or ":" in part or part.endswith((".", " ")) for part in pieces)):
                raise ValueError("ZIP contains ambiguous or invalid member paths")
            parents = {"/".join(pieces[:depth]).casefold() for depth in range(1, len(pieces))}
            if parents & files or (not path.endswith("/") and key in directories):
                raise ValueError("ZIP contains conflicting file and folder paths")
            names.add(key)
            directories.update(parents)
            if path.endswith("/"):
                directories.add(key)
            else:
                files.add(key)
            members.append((path, source.read(entry)))
        return members


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def process_files(uploads, humanize, progress=None, *, word_copyedit=None):
    """uploads: list of (filename, bytes). humanize: fn(text) -> (text, report).

    Pass word_copyedit to use a separate editorial pass for Word files.
    Returns (zip_bytes, results:list[FileResult], total_changes:int).
    """
    results: list[FileResult] = []
    out_buf = io.BytesIO()
    processed: list[tuple[str, bytes]] = []
    paths = set()
    archive_prefixes = set()

    def store(path, data):
        candidate = path
        stem, dot, extension = path.rpartition(".")
        if not dot or "/" in extension:
            stem, dot, extension = path, "", ""
        suffix = 2
        while candidate.casefold() in paths:
            candidate = f"{stem}_{suffix}{dot}{extension}"
            suffix += 1
        paths.add(candidate.casefold())
        processed.append((candidate, data))
        return candidate

    def handle(name, blob, index, prefix=""):
        label = f"{prefix} → {name}" if prefix else name
        arc = f"{prefix}/{name}" if prefix else name
        fn = _handler_for(_ext(name))
        if fn is None:
            store(arc, blob)
            results.append(FileResult(label, b"", status="Ready in ZIP (Preserved Untouched)",
                                      untouched=True))
            return
        coverage = {}
        file_reports = []
        try:
            if fn is _do_docx:
                if progress:
                    progress(index, len(uploads), label, "inspecting Word document structure")

                def word_progress(done, total):
                    if progress and (done == total or done % max(1, total // 100) == 0):
                        action = "copyediting and checking" if word_copyedit else "reviewing"
                        progress(index, len(uploads), label, f"{action} Word text chunks {done:,}/{total:,}")

                new_bytes, words, pb, pa = fn(
                    name, blob, word_copyedit or humanize, file_reports, word_progress, coverage,
                    protect_bibliography=True,
                )
            else:
                new_bytes, words, pb, pa = fn(name, blob, humanize, file_reports)
        except Exception as exc:                        # never lose a file
            message = str(exc) or exc.__class__.__name__
            store(arc, blob)
            status = f"Not processed · {message} (file preserved)"
            results.append(FileResult(label, b"", status=status, untouched=True,
                                      coverage=coverage, error=message))
            return
        if coverage and not any(part.reviewed for part in coverage.values()):
            store(arc, blob)
            results.append(FileResult(label, b"", words, status="No editable prose found",
                                      untouched=True, coverage=coverage))
            return
        stem, dot, x = name.rpartition(".")
        arc_h = store(arc if prefix else f"{stem}_humanized.{x}", new_bytes)
        status = "Ready in ZIP" + (" (Humanized in ZIP)" if prefix else "")
        if new_bytes == blob:
            status = "Reviewed · no edits applied"
        results.append(FileResult(label, b"" if prefix else new_bytes, words, status=status,
                                  changes=sum(len(report.changes) for report in file_reports),
                                  preview_before=pb, preview_after=pa,
                                  output_name=arc_h, coverage=coverage))

    n = len(uploads)
    for i, (fname, blob) in enumerate(uploads):
        fname = fname.replace("\\", "/").rsplit("/", 1)[-1]
        if fname in {"", ".", ".."} or ":" in fname:
            fname = "upload"
        if progress:
            progress(i, n, fname, "detecting")
        is_zip = blob[:4] == b"PK\x03\x04" and _ext(fname) not in DOCX_EXTS | XLSX_EXTS
        if _ext(fname) == "zip" or is_zip:
            try:
                members = _archive_entries(blob)
            except (ValueError, RuntimeError, OSError, EOFError, zlib.error, zipfile.BadZipFile) as exc:
                store(fname, blob)
                results.append(FileResult(
                    fname, b"", status=f"Archive preserved ({exc})", untouched=True,
                    error=str(exc) or exc.__class__.__name__,
                ))
                continue
            prefix = fname
            suffix = 2
            while prefix.casefold() in archive_prefixes:
                prefix = f"{fname}_{suffix}"
                suffix += 1
            archive_prefixes.add(prefix.casefold())
            if not members:
                store(fname, blob)
                results.append(FileResult(fname, b"", status="Empty archive preserved", untouched=True))
            for path, data in members:
                if path.endswith("/"):
                    store(f"{prefix}/{path}", data)
                    continue
                if progress:
                    progress(i, n, f"{fname} → {path}", "humanizing")
                handle(path, data, i, prefix=prefix)
            continue
        if progress:
            progress(i, n, fname, "humanizing")
        handle(fname, blob, i)

    with zipfile.ZipFile(out_buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for arc, data in processed:
            zout.writestr(arc, data)

    total_changes = sum(r.changes for r in results)
    return out_buf.getvalue(), results, total_changes
