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

- **Direct text:** Writing styles, four starting profiles, independent wording,
  structure and tone strengths, synonym alignment, 14 rule switches, repeatable
  edits, protected terms with JSON import, voice-sample matching, word limits,
  editable revisions, highlighted changes, and a plain-text download.
- **Writing report:** Review repeated phrases, sentence openings and long
  sentences in either draft. Download the findings as text.
- **Word:** Standard rewrite by default (full humanisation) plus an optional
  Careful copyedit light proofing pass, formatting-aware edits, reference
  protection in both modes, and a coverage report for the body, tables,
  headers, footers, and notes. Corrupt files are named.
- **Document and ZIP uploads:** Text, Markdown, LaTeX, spreadsheets, and
  supported source files. Single documents keep their original extension.
  Results for ZIPs keep member names and folder structure.
- **Code comments:** Language-aware rewriting with source downloads.
- **Citations:** Author–date, numbered, and LaTeX markers from your own
  references, in-text insertion into a pasted draft, and BibTeX/JSON downloads.
- **Compare documents:** Shared vocabulary, word-frequency cosine, 5-gram
  overlap, Winnowing fingerprints, TF-IDF cosine, LCS match, matching passages
  with coverage, an overlap band and a downloadable report.

For details and format limits, see [How TurnitInk Works](HOW_IT_WORKS.md).
See the [studio review](STUDIO_AUDIT.md) for a feature comparison and audit.

## Verify

```powershell
python -X utf8 test_docproc.py
python -X utf8 -m unittest test_review test_features test_app -v
```

PDF uploads are not supported.
