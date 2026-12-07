"""TurnitInk — document & batch-ZIP processing.

In-place humanization with structure preservation:

- Plain-text docs (.txt/.md/.markdown/.qmd/.rmd) — whole-text humanize, chunked.
- LaTeX (.tex) — prose humanized; \\commands, math ($...$, $$...$$) and
  environments preserved.
- Spreadsheets (.csv/.tsv/.tab/.psv, .xlsx/.xlsm/.xltm/.xltx) — cell-by-cell;
  formulas (=...) and numbers untouched, structure preserved.
- Word (.docx) — paragraphs & table cells humanized; paragraph styles kept.
- Code (py/js/ts/java/c/cpp/go/rs/...) — only comments humanized; code untouched.
- ZIP — supported entries humanized in place; images, binaries and unknown
  types copied byte-for-byte, untouched.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field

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

# comment syntax per family (line markers); block comments handled for C-style
_HASH = {"py", "pyw", "r", "sh", "bash", "zsh", "ps1", "yaml", "yml", "toml"}
_SLASH = {
    "java", "cs", "js", "jsx", "ts", "tsx", "go", "rs", "php", "swift", "kt",
    "scala", "c", "cpp", "cc", "cxx", "h", "hpp", "css",
}
_DASH = {"sql"}
_HTML = {"html", "xml"}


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


def _humanize_chunked(text: str, humanize, report_sink: list,
                      progress=None, chunk_words: int = 300) -> str:
    """Split long prose into paragraph-sized chunks so huge docs stay fast."""
    paras = re.split(r"(\n\s*\n|\n)", text)
    out, done = [], 0
    total = sum(1 for seg in paras if seg.strip())
    for seg in paras:
        if not seg.strip() or not _looks_prose(seg):
            out.append(seg)
            continue
        h, rep = humanize(seg)
        report_sink.append(rep)
        out.append(h)
        done += 1
        if progress:
            progress(done, total)
    return "".join(out)


# ---------------------------------------------------------------------------
# Format handlers — each returns (new_bytes, words, preview_before, preview_after)
# ---------------------------------------------------------------------------

def _do_text(name: str, blob: bytes, humanize, sink, progress=None):
    text = blob.decode("utf-8", errors="replace")
    before = text[:600]
    new = _humanize_chunked(text, humanize, sink, progress)
    return new.encode("utf-8"), len(text.split()), before, new[:600]


_TEX_MASK = re.compile(
    r"(\$\$.*?\$\$|\$[^$]+\$|\\begin\{[^}]*\}.*?\\end\{[^}]*\}|\\[a-zA-Z]+\*?(?:\[[^\]]*\])?(?:\{[^}]*\})?|%[^\n]*)",
    re.DOTALL,
)


def _do_tex(name: str, blob: bytes, humanize, sink, progress=None):
    text = blob.decode("utf-8", errors="replace")
    before = text[:600]
    parts = _TEX_MASK.split(text)
    out = []
    total = sum(1 for i in range(0, len(parts), 2) if _looks_prose(parts[i]))
    done = 0
    for i, part in enumerate(parts):
        if i % 2 == 0 and _looks_prose(part):          # prose segment
            h, rep = humanize(part)
            sink.append(rep)
            out.append(h)
            done += 1
            if progress:
                progress(done, total)
        else:                                          # command/math/comment: keep
            out.append(part)
    new = "".join(out)
    return new.encode("utf-8"), len(text.split()), before, new[:600]


def _do_sheet(name: str, blob: bytes, humanize, sink, progress=None):
    text = blob.decode("utf-8-sig", errors="replace")
    dialect = _DELIMS.get(_ext(name), ",")
    rows = list(csv.reader(io.StringIO(text), delimiter=dialect))
    cells = [(r, c) for r, row in enumerate(rows) for c, v in enumerate(row)
             if _looks_prose(v) and not v.lstrip().startswith("=")]
    total = len(cells)
    for i, (r, c) in enumerate(cells):
        h, rep = humanize(rows[r][c])
        sink.append(rep)
        rows[r][c] = h
        if progress:
            progress(i + 1, total)
    buf = io.StringIO()
    csv.writer(buf, delimiter=dialect, lineterminator="\n").writerows(rows)
    words = len(text.split())
    return buf.getvalue().encode("utf-8"), words, text[:600], buf.getvalue()[:600]


def _do_xlsx(name: str, blob: bytes, humanize, sink, progress=None):
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(blob), keep_vba=_ext(name) in {"xlsm", "xltm"})
    cells = []
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if (isinstance(cell.value, str) and _looks_prose(cell.value)
                        and not cell.value.lstrip().startswith("=")):
                    cells.append(cell)
    total = len(cells)
    words = sum(len(c.value.split()) for c in cells)
    for i, cell in enumerate(cells):
        h, rep = humanize(cell.value)
        sink.append(rep)
        cell.value = h
        if progress:
            progress(i + 1, total)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), words, "", ""


def _do_docx(name: str, blob: bytes, humanize, sink, progress=None):
    import docx
    doc = docx.Document(io.BytesIO(blob))
    paras = [p for p in doc.paragraphs if _looks_prose(p.text)]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                paras.extend(p for p in cell.paragraphs if _looks_prose(p.text))
    total = len(paras)
    words = sum(len(p.text.split()) for p in paras)
    before = "\n".join(p.text for p in paras[:3])[:600]
    for i, p in enumerate(paras):
        h, rep = humanize(p.text)
        sink.append(rep)
        style = p.style
        for run in list(p.runs):                       # clear old runs
            run.text = ""
        if p.runs:
            p.runs[0].text = h                         # keep first run's formatting
        else:
            p.add_run(h)
        p.style = style
        if progress:
            progress(i + 1, total)
    after = "\n".join(p.text for p in paras[:3])[:600]
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), words, before, after


_BLOCK_C = re.compile(r"/\*(.*?)\*/", re.DOTALL)


def _sub_body(m, humanize, sink, count):
    body = m.group(1)
    if not _looks_prose(body):
        return body
    h, rep = humanize(body.strip())
    sink.append(rep)
    count[0] += 1
    return " " + h + " "


def _do_code(name: str, blob: bytes, humanize, sink, progress=None):
    """Humanize comments only — executable code stays untouched."""
    ext = _ext(name)
    text = blob.decode("utf-8", errors="replace")
    count = [0]

    if ext in _HASH:
        text = re.sub(r"#([^\n]+)",
                      lambda m: "#" + _sub_body(m, humanize, sink, count), text)
    if ext in _DASH:
        text = re.sub(r"--([^\n]+)",
                      lambda m: "--" + _sub_body(m, humanize, sink, count), text)
    if ext in _HTML:
        text = re.sub(r"<!--(.*?)-->",
                      lambda m: "<!--" + _sub_body(m, humanize, sink, count) + "-->",
                      text, flags=re.DOTALL)
    if ext in _SLASH or ext == "css":
        text = _BLOCK_C.sub(
            lambda m: "/*" + _sub_body(m, humanize, sink, count) + "*/", text)
        text = re.sub(r"//([^\n]+)",
                      lambda m: "//" + _sub_body(m, humanize, sink, count), text)
    return text.encode("utf-8"), len(text.split()), "", ""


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


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def process_files(uploads, humanize, progress=None):
    """uploads: list of (filename, bytes). humanize: fn(text) -> (text, report).

    Returns (zip_bytes, results:list[FileResult], total_changes:int).
    """
    results: list[FileResult] = []
    sink: list = []
    out_buf = io.BytesIO()
    processed: list[tuple[str, bytes, str]] = []       # (arcname, data, label)

    def handle(name, blob, prefix=""):
        label = f"{prefix} → {name}" if prefix else name
        fn = _handler_for(_ext(name))
        if fn is None:
            processed.append((f"{prefix}/{name}" if prefix else name, blob, "preserved"))
            results.append(FileResult(label, b"", status="Ready in ZIP (Preserved Untouched)",
                                      untouched=True))
            return
        try:
            new_bytes, words, pb, pa = fn(name, blob, humanize, sink)
        except Exception as exc:                        # never lose a file
            processed.append((f"{prefix}/{name}" if prefix else name, blob, "preserved"))
            results.append(FileResult(label, b"", status=f"Preserved (error: {exc})",
                                      untouched=True))
            return
        arc = f"{prefix}/{name}" if prefix else name
        stem, dot, x = arc.rpartition(".")
        arc_h = f"{stem}_humanized.{x}" if dot else arc + "_humanized"
        processed.append((arc_h, new_bytes, "humanized"))
        results.append(FileResult(label, new_bytes, words,
                                  status="Ready in ZIP" + (" (Humanized in ZIP)" if prefix else ""),
                                  preview_before=pb, preview_after=pa,
                                  output_name=arc_h))

    n = len(uploads)
    for i, (fname, blob) in enumerate(uploads):
        if progress:
            progress(i, n, fname, "detecting")
        is_zip = blob[:4] == b"PK\x03\x04" and _ext(fname) not in DOCX_EXTS | XLSX_EXTS
        if _ext(fname) == "zip" or is_zip:
            try:
                zin = zipfile.ZipFile(io.BytesIO(blob))
            except zipfile.BadZipFile:
                handle(fname, blob)
                continue
            for info in zin.infolist():
                if info.is_dir():
                    continue
                if progress:
                    progress(i, n, f"{fname} → {info.filename}", "humanizing")
                handle(info.filename, zin.read(info), prefix=fname)
            continue
        if progress:
            progress(i, n, fname, "humanizing")
        handle(fname, blob)

    with zipfile.ZipFile(out_buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for arc, data, _kind in processed:
            zout.writestr(arc, data)

    total_changes = sum(len(r.changes) for r in sink)
    return out_buf.getvalue(), results, total_changes
