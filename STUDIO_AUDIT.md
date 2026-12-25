# TurnitInk studio review

Comparison basis: TurnitInk source and the supplied Turnitout public site and
manual. The hosted engine, service benchmarks and retention claims were not
independently tested. `docs/app.html` embeds a remote app. The demo in
`docs/script.js` assigns fixed meter values, including 4% after editing.

| Workflow | TurnitInk | Differences from the reference |
| --- | --- | --- |
| Drafts | Three styles, intensity, protected phrases, exact-count option, editable revision and inline comparison | No author-sample matching or technical preset. Standard suggestions can differ between runs. |
| Writing report | Downloadable sentence lengths, recurring openings and phrases | Descriptive statistics only. No authorship probabilities or web search. |
| Documents | Word coverage, Markdown, LaTeX, Excel, delimited text, source and ZIP batches with selectable previews | No PDF conversion. Word pagination can change. Markdown and LaTeX handling is conservative, not a full parser. |
| References | Author–date, numbered and LaTeX markers, BibTeX and JSON from user-entered sources | No automatic reference discovery. The reference API’s sample bibliography explicitly contains placeholders. |
| Code | Lexer-based editing of single-line comments | No developer personas or docstring removal. Python docstrings can be read at runtime. |
| Comparison | Vocabulary overlap, term-frequency cosine and exact five-word overlap | Two pasted passages only. No external corpus or semantic matching. |
| Deployment | Streamlit with session state | No enterprise API, payment or clustered routing layer. |

## Audit findings

- **Draft fidelity:** Standard editing collapsed all whitespace and applied rules at
  zero intensity. Editing now runs by line, preserves surrounding whitespace and
  returns the original at zero. Count lock discards mismatched edits instead of
  cutting a sentence. Check wording even when length stays constant.
- **Review accuracy:** Deletions could drive the old ratio above 100%. The new
  line-aligned comparison divides the larger of inserted and removed word
  counts by the larger draft length. Moving lines manually can count as edits.
  The summary reflects manual changes; automatic details refer to engine output.
- **Stale state:** Changed document settings now invalidate previous downloads.
  Drafts survive tool navigation within the session. Clear draft removes the
  associated report. A new revision replaces manual edits.
- **Runtime:** Word copyediting now advances through protected spans rather
  than rescanning earlier ones per sentence. Sparse Excel handling uses
  openpyxl's internal cell map; rerun the sparse-sheet regression when upgrading.
  Batch totals use per-file counts rather than retaining every report.
- **Remaining limits:** ZIP limits apply per archive; processing large batches
  still requires memory for input and output. Very long single-line comparisons
  use difflib's common-token heuristic, so highlights may be approximate.
