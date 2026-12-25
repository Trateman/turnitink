# TurnitInk

A Streamlit writing studio for editing English drafts and documents, reviewing
changes, and exporting the result. TurnitInk’s implementation is independent
of [Turnitout](https://github.com/AhmadHassan-BTed/Turnitout-Humanizer).

## Run

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open <http://localhost:8501>.

## Features

- **Direct text:** Writing styles, intensity, protected terms, word limits,
  editable revisions, highlighted changes, and a plain-text download.
- **Writing report:** Review repeated phrases, sentence openings and long
  sentences in either draft. Download the findings as text.
- **Word:** Careful manuscript mode, formatting-aware edits, and a coverage
  report for the body, tables, headers, footers, and notes.
- **Document and ZIP uploads:** Text, Markdown, LaTeX, spreadsheets, and
  supported source files. Single documents keep their original extension.
  Results for ZIPs keep member names and folder structure.
- **Code comments:** Language-aware rewriting with source downloads.
- **Citations:** Author–date, numbered, and LaTeX citation examples from your
  own references, with BibTeX and JSON downloads.
- **Compare documents:** Shared vocabulary, word frequency similarity, and
  exact phrase overlap.

For details and format limits, see [How TurnitInk Works](HOW_IT_WORKS.md).
See the [studio review](STUDIO_AUDIT.md) for a feature comparison and audit.

## Verify

```powershell
python -X utf8 test_docproc.py
python -X utf8 -m unittest test_review
```
