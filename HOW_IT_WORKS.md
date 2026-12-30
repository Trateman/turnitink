# How TurnitInk Works

TurnitInk is a rules-based editor for English text. Start in **Direct text**
for a draft, or use **Documents & ZIP** to keep the original file format.
Review the output for meaning before using it.

## Editing text

Choose a writing style and an intensity. **Advanced settings** controls
the rewrite groups, individual transformations, synonym rate, sentence
splitting, repeatability and protected terms.

| Starting profile | Intensity | Wording | Structure | Tone | Synonym alignment |
| --- | ---: | ---: | ---: | ---: | ---: |
| Light | 30 | 80 | 20 | 30 | 70 |
| Balanced | 75 | 100 | 75 | 65 | 85 |
| Deep | 100 | 100 | 100 | 80 | 100 |
| Structure only | 100 | 0 | 100 | 0 | 0 |

Profiles set the sliders. Individual rule switches are retained. Strengths
scale intensity: 80% intensity and 50% structure give a 40% structure setting.
These values control eligible rules, not the percentage of text replaced.
Use **Deep** for broader edits or **Structure only** to keep terminology while
moving simple introductory clauses and turning explicit passives into active
sentences. **Split from (words)** sets the minimum length for splitting at
a supported clause boundary. **Repeatable edits** reuses the variation seed
for the same text and settings in the same engine version; leave it off to
randomize choices between runs.

**Synonym alignment** is the probability of using a safe synonym when
**Vary vocabulary** is enabled. Set it to 0% to turn synonym swaps off while
keeping other wording rules, or raise it for broader vocabulary variation.

The 14 rule switches are grouped by strength:

- **Wording:** Simplify clichés, Shorten wordy phrases, Vary vocabulary,
  Use direct verbs.
- **Structure:** Prefer active voice, Move introductory clauses, Join short
  sentences, Split long sentences, Trim relative clauses.
- **Tone:** Vary articles, Adjust contractions, Simplify dashes, Add
  transitions, Add closing phrases.

At 0% a group is off and its switches are disabled. **Add transitions** and
**Add closing phrases** are off by default because they add words.

**Protected terms** accepts comma-separated words or phrases. You can also
import a JSON list of strings, or an object with a `protected_terms` (or
`terms` / `protected`) list. Both sources are combined without duplicates.
Protected terms are preserved during wording changes.

**Match a writing sample (Beta)** measures sentence length, sentence-length
variation and contraction rate in a sample you paste. **Match sample voice**
sets Writing style, Tone strength and Split from to echo those surface traits.
**Undo matched voice** restores the previous settings. The match does not
clone an author's voice or predict detector results.

These controls apply to direct text and standard document processing, which is
the default for Word files. **Careful copyedit** is an optional light proofing
pass that fixes only a short list of wordy phrases and respects zero intensity,
count lock and protected terms.

The engine proposes wording and sentence edits in several passes. It keeps the
source punctuation and spacing when making token-level substitutions. If a
revision would change a protected phrase, citation, figure, URL, or quotation
the editor recognises, it falls back to a conservative copyedit.

Set intensity to zero to skip edits. **Keep word count** rejects automatic
revisions that change the whitespace-separated word count of an edited line or
careful Word chunk. **Word limit** tracks the target for pasted drafts without
truncating anything. Manual edits can change the count.

Edit the revised draft directly or choose **Undo manual edits** to restore
the automatic version. **Highlight changes** compares the result with the exact draft
that was edited. The revision summary shows text changes and execution time.
These measures describe edits; they do not predict third-party detector results.

TurnitInk is a writing and editing tool, not a way to disguise AI-written work
or defeat an AI detector. Detector scores are probabilistic and can be wrong.
Use the edits as a starting point, check each change for accuracy, and add your
own examples, evidence and citations before submitting.

In **Writing report**, select either draft and choose **Analyze writing**.
The report treats line breaks as boundaries, counts repeated three-word
phrases within sentences, and lists sentences longer than 30 words.

## Editing documents

- **Word:** **Standard rewrite** is the default, applying the writing style,
  intensity and advanced rules. It scans every paragraph in the body, including
  nested tables, as well as headers, footers, footnotes and endnotes. Eligible
  prose is checked word-by-word and the coverage report shows paragraphs
  scanned, prose paragraphs/chunks checked, paragraphs revised, and protected
  or non-prose paragraphs left unchanged. Word controls automatic pagination,
  so page numbers cannot be known reliably until Word lays out the revised
  file. **Careful copyedit** is a light proofing pass that fixes only a short
  list of wordy phrases; if it changes under 5% of reviewed paragraphs the app
  says so and points back to Standard rewrite. Reference lists (References,
  Bibliography, Works Cited, Literature Cited, or bibliography/reference
  paragraph styles) are left unchanged in both modes.
- **Markdown and LaTeX:** TurnitInk conservatively edits prose, preserving
  Markdown front matter, fenced code, and syntax-rich lines, and recognising
  common LaTeX commands, maths, and literal environments.
- **Spreadsheets:** Text cells can be revised; formulas and numeric values are
  left intact. CSV keeps its UTF-8 byte-order mark and line ending when present.
- **ZIP:** The output keeps member names and folder hierarchy under an archive
  folder. Unsupported members are copied unchanged. Invalid or oversized
  archives are returned whole in the results instead of halting other uploads.
- **Unreadable files:** A corrupt Word file or unreadable archive is preserved
  unchanged and reported by name with its error. Other uploads in the same
  batch still finish.

An individual supported document downloads in its original extension. Multiple
uploads and ZIP inputs download as a results archive.

PDF uploads are not supported. Convert PDFs to a supported format before use.

## Other tools

**Code comments** edits prose in comments identified by the selected language's
lexer. Strings and recognised directives are preserved. It leaves multiline
comment blocks unchanged.

**Citations** formats the source metadata you provide into author-date,
numbered and LaTeX markers, then exports the list as BibTeX or JSON. After
adding at least one verified reference, use **Insert a citation into a draft**
to choose a style, paste a draft or upload a UTF-8 `.txt`/`.md`/`.markdown`
file, select a sentence and place the marker before the sentence's final
punctuation. Download the result as `cited_draft.txt`. TurnitInk never invents
placeholder authors or references.

**Compare documents** reports six overlap measures:

- Shared vocabulary (Jaccard overlap of unique words).
- Word-frequency cosine.
- 5-gram overlap (Jaccard overlap of distinct five-word sequences).
- Winnowing fingerprint similarity (minimum-hash fingerprints).
- TF-IDF cosine.
- LCS match (longest common subsequence divided by the longer document).

It also lists up to ten matching passages with their length and coverage of
the shorter document, matching five-word phrases, an overlap band, and a
downloadable report. These are pairwise text metrics, not an originality,
plagiarism or authorship verdict.
