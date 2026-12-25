# How TurnitInk Works

TurnitInk is a rules-based editor for English text. Start in **Direct text**
for a draft, or use **Documents & ZIP** to keep the original file format.
Review the output for meaning before using it.

## Editing text

Choose a writing style and an intensity. **Advanced settings** controls
individual transformations and lets you list protected terms or phrases.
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

In **Writing report**, select either draft and choose **Analyze writing**.
The report treats line breaks as boundaries, counts repeated three-word
phrases within sentences, and lists sentences longer than 30 words.

## Editing documents

- **Word:** Careful manuscript editing is the default. It checks eligible prose
  in the body, including nested tables, as well as headers, footers, and notes.
  It reports how many paragraphs and chunks were inspected and revised.
  Word controls automatic pagination, so the report does not estimate page
  counts. **Standard rewrite** is available for broader changes.
- **Markdown and LaTeX:** TurnitInk conservatively edits prose, preserving
  Markdown front matter, fenced code, and syntax-rich lines, and recognising
  common LaTeX commands, maths, and literal environments.
- **Spreadsheets:** Text cells can be revised; formulas and numeric values are
  left intact. CSV keeps its UTF-8 byte-order mark and line ending when present.
- **ZIP:** The output keeps member names and folder hierarchy under an archive
  folder. Unsupported members are copied unchanged. Invalid or oversized
  archives are returned whole in the results instead of halting other uploads.

An individual supported document downloads in its original extension. Multiple
uploads and ZIP inputs download as a results archive.

## Other tools

**Code comments** edits prose in comments identified by the selected language’s
lexer. Strings and recognised directives are preserved. It leaves multiline
comment blocks unchanged.

**Citations** formats the source metadata you provide into author–date,
numbered, and LaTeX citation examples. Export the reference list as BibTeX or JSON.

**Compare documents** reports shared vocabulary, cosine similarity of word
frequencies, and overlap of distinct five-word phrases. Review exact matches in
context; these are pairwise text metrics, not an originality verdict.
