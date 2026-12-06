# How TurnitInk Works

**TurnitInk** is a programmatic text humanizer. It does *not* pass your text
through another AI model — it deterministically and probabilistically
reorganizes **syntax, rhythm, and vocabulary** so the writing reads natural
and sheds the statistical signatures that AI detectors key on.

---

## The transformation pipeline

Every run of **🪄 Humanize Text** passes your text through these stages,
each one controllable from **🎚️ Advanced Settings & Protected Terms**:

| # | Pass | What it does |
|---|------|--------------|
| 1 | **AI-phrase cleanup** | Removes detector-bait clichés — "utilize" → "use", "plays a crucial role" → "matters", "delve into" → "explore", "furthermore" → "also" (40+ phrases, 70+ words) |
| 2 | **Contraction swapping** | Academic style expands (`don't` → `do not`); Conversational/Casual contract |
| 3 | **Curated synonym swapping** | POS-aware (NLTK part-of-speech tagging) with correct inflection (lemminflect). Replacements come from a hand-checked map — never sense-drifting swaps like "artificial" → "unreal" |
| 4 | **Determiner variation** | Number-safe: "the" → "this" only before singular nouns |
| 5 | **Em-dash removal** | "—" is a well-known AI tell: "works — but it needs" → "works, and yet, it needs" |
| 6 | **Burstiness** | Fuses runs of short sentences (neutral connectors only) and splits 32+ word sentences at safe conjunctions — detectors flag uniform sentence length |
| 7 | **Transition injection** | Additive-only openers ("Notably,", "Plus,") — never invents false contrast |
| 8 | **Discourse markers** | Occasional sentence-final markers ("…, on the whole.") |
| 9 | **Opener variation** | Rotates repeated sentence openings |
| 10 | **Polish** | a/an agreement, capitalization, spacing, abbreviation-safe (`et al.`, `i.e.`, `Dr.`) |

Every pass is probability-scaled by the **Humanizing Intensity** slider, and
**every click produces a fresh variant** — re-running the same text never
returns the identical output.

## Controls

- **Format Selection** — Auto-Detect, Plain Text, Markdown, LaTeX, Code, CSV, XLSX, DOCX
- **Language** — Auto detects. TurnitInk currently humanizes English; other
  languages pass through unchanged
- **Style Preset** — Conversational / Daily English (Maximum AI Evasion),
  Academic / Technical, Casual / Informal
- **Humanizing Intensity** (0–100) — how aggressively passes fire
- **Code Mode Preset** — optimizations for source-code comments
- **Insert Citations** — placeholder citation counts while humanizing
- **Protected Terms** — comma-separated words/phrases the synonym pass must
  never touch (names, technical terms, variables)

## Reading the result

- **X% Rewritten (n/N words) • a/b Sentences Modified • k Pruned** — coverage stats
- **Highlight Changes (Beta)** — colored inline diff:
  🟡 Modified · 🟢 Added · 🔵 Reordered · 🔴 Pruned
- **Humanizing Summary** — total transformations, execution time, detected format
- **Telemetry & Transformation Breakdown** — detector-signal metrics:
  - **Burstiness (length σ)** — sentence-length variation; higher is more human
  - **AI-phrase hits** — clichés remaining; lower is better
  - plus the full change log for the run

## Verify before you submit

No tool can guarantee a detector score. After humanizing, paste the result into
[QuillBot's AI Content Detector](https://quillbot.com/ai-content-detector) for a
quick free check — the source of truth remains Turnitin itself. Always review
the output for meaning before using it in academic work.

## Privacy

Nothing is saved, stored, or logged. The engine runs in-memory; your text is
processed and immediately discarded.

## FAQ

**Does it use AI to fight AI?**
No — transformations are programmatic (rule + corpus driven), so no fresh LLM
fingerprints are introduced. Optional BYOK AI assist (pre-rewrite / final check)
is available in Advanced Settings if you want it.

**Why free?**
Built by an MSc student who lived the false-flag problem. See the landing page.

**Limitations?**
Non-English text passes through unchanged for now. Extremely technical writing
should use Protected Terms generously.

---

*Not affiliated with Turnitin, GPTZero, ZeroGPT, or QuillBot.*
