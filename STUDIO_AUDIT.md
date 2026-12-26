# TurnitInk studio review

Comparison basis: TurnitInk source and the supplied Turnitout public site and
manual. The hosted engine, service benchmarks and retention claims were not
independently tested. `docs/app.html` embeds a remote app. The demo in
`docs/script.js` assigns fixed meter values, including 4% after editing.

| Workflow | TurnitInk | Differences from the reference |
| --- | --- | --- |
| Drafts | Three styles, four intensity profiles, independent wording, structure and tone controls, synonym alignment, 14 rule switches, repeatable edits, JSON or comma protected phrases, exact-count option and inline comparison | No author-sample cloning or technical preset. Standard suggestions can differ between runs unless a seed is set. Voice matching only sets surface controls. |
| Writing report | Downloadable sentence lengths, recurring openings and phrases | Descriptive statistics only. No authorship probabilities or web search. |
| Documents | Word coverage, Markdown, LaTeX, Excel, delimited text, source and ZIP batches with selectable previews; reference sections protected in both Word modes; corrupt files named in errors | No PDF conversion. Word pagination can change. Markdown and LaTeX handling is conservative, not a full parser. |
| References | Author–date, numbered and LaTeX markers, in-text citation insertion into a pasted draft, BibTeX and JSON from user-entered sources | No automatic reference discovery or placeholder generation. The reference API's sample bibliography explicitly contains placeholders. |
| Code | Lexer-based editing of single-line comments | No developer personas or docstring removal. Python docstrings can be read at runtime. |
| Comparison | Vocabulary overlap, word-frequency cosine, 5-gram overlap, Winnowing fingerprints, TF-IDF cosine, LCS match, matching passages and an overlap band | Two pasted passages only. No external corpus, semantic matching or originality verdict. |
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
  Removing the last upload clears the old batch. Drafts survive tool navigation
  within the session. Clear draft removes the associated report. A new revision
  replaces manual edits.
- **Document safety:** Standard Word rewriting is the default and skips
  reference sections, as does the optional Careful copyedit light pass. Corrupt
  Word files and unreadable archives are preserved and named in the interface
  instead of being passed through silently.
- **Word span grouping:** Non-content markers (spell-check marks, bookmarks,
  comment ranges) and layout-only page breaks no longer split a sentence into
  fragments, so each sentence is reviewed as one piece of prose while links,
  fields, breaks and objects still act as boundaries.
- **Word completeness:** Every paragraph in supported Word text parts is
  scanned. The interface reports the full scan, eligible prose chunks checked,
  revisions applied, and protected/non-prose paragraphs intentionally left
  unchanged. DOCX pagination is layout-dependent, so a true page count is
  only available after Word renders the output.
- **Advanced controls:** Wording, Structure and Tone are independent strengths.
  Synonym alignment controls vocabulary swaps separately; phrase cleanup is
  split into cliché removal and wordy-phrase shortening. Protected terms can be
  typed or imported from JSON. A pasted writing sample can calibrate style,
  Tone and Split from, with an undo action.
- **Comparisons:** The checker now exposes six overlap measures, matching
  passage excerpts, coverage, an overlap band and a downloadable report. These
  remain descriptive pairwise metrics, not a Turnitin score.
- **Citations:** Verified references can be inserted at the end of a chosen
  sentence in three styles. No external AI prompt or invented placeholder is
  required.
- **Runtime:** Word copyediting now advances through protected spans rather
  than rescanning earlier ones per sentence. Sparse Excel handling uses
  openpyxl's internal cell map; rerun the sparse-sheet regression when upgrading.
  Batch totals use per-file counts rather than retaining every report.
- **Remaining limits:** ZIP limits apply per archive; processing large batches
  still requires memory for input and output. Very long single-line comparisons
  use difflib's common-token heuristic, so highlights may be approximate. LCS
  and passage comparison use a block-based fallback for very large pairs.
