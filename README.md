# TurnitInk

**Intelligent Stylistic Enhancer & Similarity Checker** — a Streamlit app that
programmatically reorganizes syntax, rhythm, and vocabulary so writing reads
natural and human. Inspired by turnitout.streamlit.app; all code and the
transformation engine here are independent re-implementations.

## Run

```powershell
pip install streamlit nltk wordfreq lemminflect
cd turnitink
python -m streamlit run app.py
```

Opens at <http://localhost:8501>.

## Features

- **Plagiarism & AI Remover**: multi-pass humanizing engine
  (`humanizer.py`) — AI-cliché cleanup ("utilize" → "use", "plays a crucial
  role" → "matters"), curated POS-aware synonyms (NLTK + lemminflect),
  contraction swap, em-dash removal ("— but" → ", and yet,"), burstiness
  (sentence fusion/split, semicolon splitting), transition & discourse-marker
  variation, opener rotation, relative-clause trim ("that was collected" →
  "collected"), grammar polish (a/an agreement, abbreviation-safe: et al., i.e.)
  — with proper-noun guards so fusion/transitions never mangle names
- **Fresh variant every run** (non-deterministic), intensity slider 0–100
- **Style presets**: Conversational / Academic / Casual (register-aware)
- **Protected terms** blacklist, 18 fine-grained transformation toggles
- **Result stats**: % rewritten, sentences modified, pruned; detected format &
  language; Humanizing Summary with transformation count & execution time
- **Colored highlight diff**: Modified (yellow) · Added (green) · Reordered
  (blue) · Pruned (red strikethrough)
- **Detector-signals panel**: burstiness σ, AI-phrase hits before/after
- Code Comment Humanizer, Citation Inserter, Pairwise Similarity (basic)
- **Document / Batch ZIP**: multi-file & ZIP upload; DOCX (styles preserved),
  Excel/CSV (formulas preserved), LaTeX (commands & math preserved), Markdown/
  TXT, and code files (comments only) humanized in place; images & binaries in
  ZIPs pass through byte-identical. Single documents download in their original
  extension; multiple uploads and ZIP inputs download as a branded archive.
  Both show a per-file breakdown and change preview.

## Notes

- Not affiliated with Turnitin, GPTZero, QuillBot, or the original Turnitout.
- No text is saved, stored, or logged — everything runs locally.
- Detection scores can only be confirmed by the actual detectors; this app
  maximizes known proxy signals (cliché removal, burstiness, opener variety).
