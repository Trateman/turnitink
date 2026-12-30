"""TurnitInk writing studio, built with Streamlit."""

import mimetypes
import time

import streamlit as st
from review import revision_diff, writing_report

st.set_page_config(
    page_title="TurnitInk — Writing Studio",
    page_icon="✒️",
    layout="wide",
    initial_sidebar_state="auto",
)


@st.cache_resource
def _load_engine():
    """Load the editor and its language data on first use."""
    import nltk
    from humanizer import humanize

    for package, path in (
        ("punkt_tab", "tokenizers/punkt_tab/english/"),
        ("averaged_perceptron_tagger_eng", "taggers/averaged_perceptron_tagger_eng/"),
    ):
        try:
            nltk.data.find(path)
        except LookupError:
            nltk.download(package, quiet=True)
    return humanize

# ----------------------------------------------------------------------------
# Links (match the original)
# ----------------------------------------------------------------------------
REPO = "https://github.com/trateman/turnitink"
DOCS = REPO + "/blob/main/HOW_IT_WORKS.md"
ISSUES = REPO + "/issues"
DEV_GH = "https://github.com/trateman"
AUTHORSHIP_NOTE = (
    "These edits improve clarity, wording and structure. They are not a way to "
    "disguise AI-written work or guarantee the result of any AI detector. Review "
    "every edit and add your own evidence, examples and citations."
)

# ----------------------------------------------------------------------------
# Custom CSS
# ----------------------------------------------------------------------------
st.markdown(
    """
<style>
.block-container {
    max-width: 76rem;
    padding: 3.25rem clamp(1rem, 4vw, 3.5rem) 2rem;
}
.stAppDeployButton { display: none; }
.studio-hero {
    border-bottom: 1px solid #405452;
    padding: 0 0 1.3rem;
}
.studio-hero .eyebrow, .studio-brand {
    color: #79e3c0;
    font-size: .78rem;
    font-weight: 700;
    letter-spacing: .16em;
    text-transform: uppercase;
}
.studio-hero h1 {
    color: #f5f1e9;
    font: 500 clamp(2rem, 4vw, 3rem)/1.05 Georgia, serif;
    letter-spacing: -.035em;
    margin: .55rem 0;
    padding: 0;
}
.studio-hero p { color: #c8d0da; margin: 0; max-width: 42rem; }
[data-testid="stSidebar"] .stButton button { justify-content: flex-start; }
[data-testid="stTabs"] button[role="tab"], .stButton button, .stDownloadButton button {
    min-height: 2.75rem;
}
button[kind="primary"] { color: #161b22; }
button:focus-visible, a:focus-visible { outline: 2px solid #79e3c0; outline-offset: 2px; }
.st-key-studio_editor textarea {
    font: 1.1rem/1.7 Georgia, serif;
    padding: 1.2rem;
}
[data-testid="stMetric"] {
    background: #1b282a;
    border-radius: .7rem;
    padding: .8rem 1rem;
}
.st-key-studio_editor textarea:disabled {
    color: #f5f1e9;
    -webkit-text-fill-color: #f5f1e9;
    opacity: 1;
}
.st-key-studio_editor textarea::placeholder {
    color: #adb8c6;
    -webkit-text-fill-color: #adb8c6;
}
.revision-diff {
    background: #1b282a;
    border: 1px solid #394554;
    border-radius: .5rem;
    line-height: 1.65;
    min-height: 15rem;
    overflow-wrap: anywhere;
    padding: 1rem;
}
.hl-mod { background: rgba(255, 209, 102, 0.16); color: #ffd166; border-radius: 3px; padding: 0 2px; }
.hl-add { background: rgba(74, 222, 128, 0.15); color: #4ade80; border-radius: 3px; padding: 0 2px; }
.hl-del { background: rgba(248, 113, 113, 0.15); color: #f87171; text-decoration: line-through; border-radius: 3px; padding: 0 2px; }
.hl-reo { background: rgba(96, 165, 250, 0.15); color: #60a5fa; border-radius: 3px; padding: 0 2px; }

.st-key-studio_editor, .st-key-studio_settings, .st-key-studio_document_actions {
    container-type: inline-size;
}
@container (max-width: 36rem) {
    [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
    [data-testid="stColumn"] { flex: 1 1 100%; min-width: 0; }
}
</style>
""",
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------------
if "page" not in st.session_state:
    st.session_state.page = "remover"
if "original_text" not in st.session_state:
    st.session_state.original_text = ""
if "humanized_result" not in st.session_state:
    st.session_state.humanized_result = ""


def _clear_all():
    st.session_state.original_text = ""
    st.session_state.humanized_result = ""
    st.session_state.revision_text = ""
    for key in ("last_source", "last_report", "last_elapsed", "last_settings", "analysis", "diff_cache"):
        st.session_state.pop(key, None)


# Streamlit deletes widget values when navigating away from their page.
for draft_key in list(st.session_state):
    if draft_key.startswith(("edit_rule_", "tune_")) or draft_key in {
        "original_text", "revision_text", "protected_terms", "word_target", "keep_count", "style", "intensity"
    }:
        st.session_state[draft_key] = st.session_state[draft_key]

# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<p class="studio-brand">✒ TurnitInk</p>', unsafe_allow_html=True)
    st.caption("Writing studio")
    nav = [
        ("remover", "Writing desk"),
        ("code", "Code comments"),
        ("similarity", "Compare documents"),
        ("citation", "Citations"),
        ("home", "About TurnitInk"),
    ]
    for key, label in nav:
        active = st.session_state.page == key
        if st.button(
            label,
            key=f"nav_{key}",
            width="stretch",
            type="primary" if active else "secondary",
        ):
            st.session_state.page = key
            st.rerun()

    st.divider()
    st.markdown(f"[Documentation]({DOCS}) · [Feedback]({ISSUES})")


def footer():
    st.divider()
    st.caption(f"TurnitInk · Built by [Vincent Emmanuel]({DEV_GH}) · [Source code]({REPO})")


# ----------------------------------------------------------------------------
# Humanizing engine (multi-pass, grammar-safe — see humanizer.py)
# ----------------------------------------------------------------------------
def _engine_humanize(text, intensity, flags, protected, style):
    return _load_engine()(text, intensity, flags, protected, style)


def draft_count(text, target):
    count = len(text.split())
    label = f"{count:,} words · {len(text):,} characters"
    if target:
        label += f" · {abs(target-count):,} {'over limit' if count > target else 'remaining'}"
    st.caption(label)


def show_report(original, revision):
    options = {"Original draft": original}
    if revision:
        options["Revised draft"] = revision
    source = st.radio("Analyze", list(options), horizontal=True)
    text = options[source]
    if not text.strip():
        st.info("Add text in the editor to see your report.")
        return
    if st.button("Analyze writing", type="primary"):
        _load_engine()
        st.session_state.analysis = (text, writing_report(text))
    saved = st.session_state.get("analysis")
    if not saved or saved[0] != text:
        return
    columns = iter(st.columns(3))
    lines = [source, ""]
    for title, value in saved[1].items():
        if isinstance(value, list):
            with st.expander(f"{title} · {len(value)}", expanded=bool(value)):
                st.text("\n\n".join(value) or "None found.")
            lines.extend(["", title, *(value or ["None found."])])
        else:
            next(columns).metric(title, value)
            lines.append(f"{title}: {value}")
    st.download_button("Download writing report", "\n".join(lines), "writing-report.txt")


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------


def page_home():
    st.title("About TurnitInk")
    st.markdown(
        "An open-source writing studio for revising English prose and reviewing edits. "
        "TurnitInk uses a rules-based engine to vary wording and sentence structure."
    )
    if st.button("Open the writing studio", type="primary"):
        st.session_state.page = "remover"
        st.rerun()
    footer()


def set_profile():
    intensity, wording, structure, tone, synonym = {
        "Light": (30, 80, 20, 30, 70),
        "Balanced": (75, 100, 75, 65, 85),
        "Deep": (100, 100, 100, 80, 100),
        "Structure only": (100, 0, 100, 0, 0),
    }[st.session_state.tune_profile]
    st.session_state.update(intensity=intensity, tune_wording=wording,
                            tune_structure=structure, tune_tone=tone,
                            tune_synonym=synonym)
    st.session_state.pop("voice_match", None)


def _match_voice():
    from voice import analyze_voice

    try:
        profile = analyze_voice(st.session_state.get("voice_sample", ""))
    except ValueError as error:
        st.session_state.voice_error = str(error)
        return
    st.session_state.voice_previous = (
        st.session_state.get("style", "Conversational"),
        st.session_state.get("tune_tone", 65),
        st.session_state.get("tune_length", 26),
    )
    st.session_state.voice_error = ""
    st.session_state.style = profile.style.capitalize()
    st.session_state.tune_tone = profile.tone
    st.session_state.tune_length = profile.split_from
    st.session_state.voice_match = profile


def _undo_voice_match():
    previous = st.session_state.pop("voice_previous", None)
    if previous:
        st.session_state.style, st.session_state.tune_tone, st.session_state.tune_length = previous
    st.session_state.pop("voice_match", None)
    st.session_state.voice_error = ""


def page_remover():
    st.markdown(
        """
<div class="studio-hero">
  <span class="eyebrow">TurnitInk &nbsp; / &nbsp; Studio</span>
  <h1>Writing desk</h1>
  <p>Refine your draft, compare edits and make the final wording yours.</p>
</div>
""",
        unsafe_allow_html=True,
    )
    with st.container(key="studio_settings", border=True):
        tone, profile, strength, lock = st.columns([3, 3, 4, 3])
        style_preset = tone.selectbox(
            "Writing style", ["Conversational", "Academic", "Casual"], key="style",
            help="Choose the tone for both pasted text and uploaded documents.",
        )
        profile.selectbox("Starting profile", ["Balanced", "Light", "Deep", "Structure only"],
                          key="tune_profile", on_change=set_profile,
                          help="Sets intensity and the three advanced strengths. Individual rule switches stay as you set them.")
        if "intensity" not in st.session_state:
            set_profile()
        intensity = strength.slider(
            "Rewrite intensity", 0, 100, key="intensity",
            help="Higher values make optional edits more frequent.",
        )
        lock.toggle("Keep word count", key="keep_count",
                    help="Skip automatic edits that change the number of whitespace-separated words in a line or Word chunk.")

    from protected import combine_protected_terms, parse_protected_terms

    with st.expander("Advanced settings"):
        st.caption("Each strength scales the main intensity. At 0% that group is off. These settings apply to direct text and standard document edits.")
        wording, structure, tone = st.columns(3)
        flags = {
            "Wording": wording.slider("Wording strength", 0, 100, key="tune_wording"),
            "Structure": structure.slider("Structure strength", 0, 100, key="tune_structure"),
            "Tone": tone.slider("Tone strength", 0, 100, key="tune_tone"),
        }
        alignment, threshold, repeat = st.columns(3)
        flags["Synonym alignment"] = alignment.slider(
            "Synonym alignment", 0, 100, key="tune_synonym",
            help="Probability of using a safe synonym when “Vary vocabulary” is on. 0% turns synonym swaps off.",
        )
        st.session_state.setdefault("tune_length", 26)
        flags["Split at"] = threshold.slider("Split from (words)", 12, 60, key="tune_length",
                                           help="Only eligible sentences with a suitable clause boundary can split.")
        fixed = repeat.toggle("Repeatable edits", key="tune_fixed",
                              help="Reuse the same random choices for the same input and settings. Leave off to randomize choices each run.")
        number = repeat.number_input("Variation seed", min_value=0, max_value=999999,
                                     key="tune_seed", disabled=not fixed)
        flags["Seed"] = number if fixed else None
        protect_col, upload_col = st.columns([2, 1])
        with protect_col:
            protected_raw = st.text_input(
                "Protected terms (comma-separated)",
                key="protected_terms",
                placeholder="e.g. calibration, uncertainty",
                help="Terms and phrases to preserve during rewriting.",
            )
        with upload_col:
            uploaded_file = st.file_uploader(
                "Import terms (.json)",
                type=["json"],
                key=f"protected_upload_{st.session_state.get('protected_upload_version', 0)}",
                help="Upload a JSON list of terms, or an object with a protected_terms list.",
            )
        uploaded_terms, upload_error = [], ""
        if uploaded_file is not None:
            try:
                uploaded_terms = parse_protected_terms(uploaded_file.getvalue())
            except ValueError as error:
                upload_error = str(error)
        if upload_error:
            st.warning(upload_error)
        elif uploaded_file is not None:
            if uploaded_terms:
                st.caption(f"Imported {len(uploaded_terms):,} protected terms from {uploaded_file.name}. Both fields are combined.")
            else:
                st.caption(f"{uploaded_file.name} contains no protected terms.")
        cols = st.columns(3)
        groups = {
            "Wording": {"Phrase Rewriting": "Simplify clichés", "Tighten wording": "Shorten wordy phrases",
                        "Synonym Swapping": "Vary vocabulary", "Direct verbs": "Use direct verbs"},
            "Structure": {"Active voice": "Prefer active voice", "Clause & Word Reorder": "Move introductory clauses",
                          "Sentence Fusion": "Join short sentences", "Split sentences": "Split long sentences",
                          "Relative-Clause Trim": "Trim relative clauses"},
            "Tone": {"Determiner Swapping": "Vary articles", "Contractions Swapping": "Adjust contractions",
                     "N-Gram Chain Breaking": "Simplify dashes", "Transition Injection": "Add transitions",
                     "Discourse Rotation": "Add closing phrases"},
        }
        for col, (group, rules) in zip(cols, groups.items()):
            col.markdown(f"**{group}**")
            for name, label in rules.items():
                rule_key = f"edit_rule_{name}"
                st.session_state.setdefault(rule_key, name not in {"Transition Injection", "Discourse Rotation"})
                flags[name] = col.toggle(label, key=rule_key, disabled=not flags[group])
        if st.session_state.keep_count:
            st.caption("Word count lock skips length-changing edits, including sentence joins and added transitions.")

    with st.expander("Match a writing sample (Beta)"):
        st.caption(
            "Paste a few paragraphs you wrote. TurnitInk measures sentence length, variation and "
            "contraction rate, then sets Writing style, Tone and Split from. It does not clone your voice or predict detector results."
        )
        st.text_area(
            "Writing sample",
            key="voice_sample",
            height=130,
            placeholder="Paste 2–4 paragraphs of your own writing.",
        )
        voice_left, voice_right = st.columns(2)
        voice_left.button("Match sample voice", key="match_voice", on_click=_match_voice,
                          width="stretch")
        voice_right.button("Undo matched voice", key="undo_voice", on_click=_undo_voice_match,
                           width="stretch", disabled="voice_match" not in st.session_state)
        if st.session_state.get("voice_error"):
            st.warning(st.session_state.voice_error)
        if st.session_state.get("voice_match"):
            st.success(st.session_state.voice_match.summary)
            st.caption("Applied to Writing style, Tone and Split from. Choosing a different Starting profile clears this match.")

    flags["Keep word count"] = st.session_state.keep_count
    protected = combine_protected_terms(protected_raw, uploaded_terms)
    style_key = style_preset.lower()
    settings = (style_key, intensity, protected_raw, tuple(uploaded_terms), tuple(flags.items()))
    tab_direct, tab_doc, tab_report = st.tabs(["Direct text", "Documents & ZIP", "Writing report"])

    with tab_direct:
        with st.container(key="studio_editor"):
            ta_left, ta_right = st.columns(2, gap="medium")
        with ta_left:
            original = st.text_area(
                "Original draft",
                key="original_text",
                height=320,
                placeholder="Paste or type the English text you’d like to revise.",
            )
            target = st.session_state.get("word_target", 0)
            draft_count(original, target)
            b1, b2 = st.columns(2)
            with b1:
                run = st.button("Revise draft", type="primary", width="stretch")
            with b2:
                st.button("Clear draft", width="stretch", on_click=_clear_all,
                          disabled=not (original or st.session_state.humanized_result))
            if run:
                if not original.strip():
                    st.warning("Enter a draft to get started.")
                else:
                    t0 = time.perf_counter()
                    with st.spinner("Revising your draft…"):
                        result, rep = _engine_humanize(original, intensity, flags, protected, style_key)
                    st.session_state.last_elapsed = time.perf_counter() - t0
                    st.session_state.humanized_result = result
                    st.session_state.last_source = original
                    st.session_state.last_report = rep
                    st.session_state.last_settings = settings
                    st.session_state.revision_text = result
        with ta_right:
            generated = st.session_state.humanized_result
            result = st.text_area(
                "Revised draft", key="revision_text", height=320, disabled=not generated,
                placeholder="Your revision will appear here. Edit it before downloading.",
            )
            if generated:
                draft_count(result, target)
                st.download_button("Download revised text", result, "turnitink-revision.txt",
                                   mime="text/plain", width="stretch", disabled=not result.strip())
                if result != generated:
                    st.button("Undo manual edits", on_click=st.session_state.update,
                              args=({"revision_text": generated},))
                if original != st.session_state.last_source or settings != st.session_state.last_settings:
                    st.info("Draft or settings changed. The revision is from your previous run.")
            else:
                st.caption("Review and download your revised draft here.")

        st.number_input("Word limit for both drafts (0 = no limit)", min_value=0, step=1, key="word_target")
        rep = st.session_state.get("last_report")
        if result and rep and rep.after:
            st.markdown("#### Revision summary")
            pair = (st.session_state.last_source, result)
            cached = st.session_state.get("diff_cache")
            if not cached or cached[0] != pair:
                st.session_state.diff_cache = (pair, revision_diff(*pair))
            markup, pct = st.session_state.diff_cache[1]
            s1, s2, s3 = st.columns(3)
            s1.metric("Automatic edits", len(rep.changes))
            s2.metric("Word count change", f"{len(result.split()) - len(st.session_state.last_source.split()):+,}")
            s3.metric("Words revised", f"{pct}%")
            st.caption(AUTHORSHIP_NOTE)
            if st.toggle("Highlight changes"):
                st.caption("Compared with the submitted draft · Underline: added · Strikethrough: removed")
                st.html('<div class="revision-diff">' + markup + "</div>")
            with st.expander("Automatic editing details"):
                st.caption(f"Before manual edits · {st.session_state.last_elapsed:.2f}s")
                b, a = rep.before, rep.after
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Sentences", a.get("sentences", 0),
                          delta=a.get("sentences", 0) - b.get("sentences", 0), delta_color="off")
                m2.metric("Avg sentence length", a.get("avg_sentence_len", 0),
                          delta=round(a.get("avg_sentence_len", 0) - b.get("avg_sentence_len", 0), 1),
                          delta_color="off")
                m3.metric("Sentence length spread", a.get("burstiness_stdev", 0),
                          delta=round(a.get("burstiness_stdev", 0) - b.get("burstiness_stdev", 0), 1),
                          delta_color="off",
                          help="Standard deviation of sentence lengths in words.")
                m4.metric("Tracked phrases", a.get("ai_phrase_hits", 0),
                          delta=a.get("ai_phrase_hits", 0) - b.get("ai_phrase_hits", 0),
                          delta_color="inverse",
                          help="Number of distinct phrases and words matched by the rewrite rules.")
                if rep.changes:
                    st.caption("Changes applied:")
                    st.markdown("\n".join(f"- {c}" for c in rep.changes[:40]))

    with tab_report:
        st.caption("Review sentence lengths and up to ten repeated openings and phrases. Counts describe your writing, not authorship.")
        show_report(original, result)

    with tab_doc:
        import docproc

        st.subheader("Upload documents")
        st.caption(
            "Single documents download in the original format. Multiple files and ZIP "
            "uploads return a ZIP archive. Unsupported files inside ZIPs are kept as-is."
        )
        uploads = st.file_uploader(
            "Choose documents or ZIP archives",
            type=docproc.UPLOAD_TYPES,
            accept_multiple_files=True,
            key=f"doc_upload_{st.session_state.get('doc_upload_version', 0)}",
        )
        # Read each upload once per Streamlit rerun. Large DOCX files can be
        # tens of megabytes, and repeatedly calling getvalue() makes the
        # selection and processing flow look stalled while copying the same
        # buffer several times.
        upload_payload = [(u.name, u.getvalue()) for u in uploads]
        formats = [docproc.detect_format(name, blob)
                   for name, blob in upload_payload]
        careful = False
        if any(fmt in {"DOCX", "ZIP archive"} for fmt in formats):
            mode = st.radio(
                "Word editing mode",
                ["Standard rewrite", "Careful copyedit"],
                horizontal=True,
                help="Standard rewrite applies your writing style, intensity and advanced rules "
                     "for full humanization. Careful copyedit is a light proofing pass that fixes "
                     "only a short list of wordy phrases.",
            )
            careful = mode == "Careful copyedit"
            if careful:
                st.caption("Careful copyedit is a light proofing pass: it fixes only a short list of "
                           "wordy phrases and usually changes very little. Choose Standard rewrite "
                           "for full humanization. Reference lists are left unchanged.")
            else:
                st.caption("Standard rewrite applies your writing style, intensity and advanced rules "
                           "to Word files. Reference lists are left unchanged.")
        upload_sig = (tuple(u.file_id for u in uploads), careful, settings)
        batch = st.session_state.get("doc_batch")
        if batch and (not uploads or batch[0] != upload_sig):
            del st.session_state.doc_batch
            batch = None
        single = len(uploads) == 1

        if uploads:
            done = batch is not None and any(not r.untouched for r in batch[3])
            single = len(uploads) == 1
            status = "Results ready" if done else "Ready to process"
            st.caption(f"{len(uploads)} {'file' if single else 'files'} selected · {status}")
            for (name, blob), fmt in zip(upload_payload, formats):
                st.text(f"{name} · {fmt}")
                if len(blob) >= 10 * 1024 * 1024:
                    st.caption(
                        f"Large file selected ({len(blob) / (1024 * 1024):.1f} MB). "
                        "The upload is complete when the filename appears above; "
                        "processing starts after you click Revise document."
                    )

            if done:
                btn_label = "Revise again"
            elif single:
                btn_label = "Revise document"
            else:
                btn_label = f"Revise {len(uploads)} documents"
            with st.container(key="studio_document_actions"):
                process_col, clear_col = st.columns([2, 1])
                process = process_col.button(btn_label, type="primary", width="stretch")
                clear = clear_col.button("Clear uploads", key="doc_clear", width="stretch")
            if clear:
                st.session_state.pop("doc_batch", None)
                st.session_state.doc_upload_version = st.session_state.get("doc_upload_version", 0) + 1
                st.rerun()

            if process:
                engine = _load_engine()

                def _hz(text):
                    return engine(text, intensity, flags, protected, style_key)

                def _copyedit_word(text):
                    from humanizer import Report, copyedit_manuscript
                    if not intensity:
                        return text, Report()
                    edited, report = copyedit_manuscript(text, protected)
                    if flags["Keep word count"] and len(edited.split()) != len(text.split()):
                        return text, Report()
                    return edited, report

                prog = st.progress(0.0, text="Processing document(s)... Please wait...")

                def _file_progress(i, n, fname, stage):
                    prog.progress(i / max(1, n),
                                  text=f"[{i + 1}/{n}] {fname}: {stage}...")

                t0 = time.perf_counter()
                zip_bytes, results, total_changes = docproc.process_files(
                    upload_payload, _hz, progress=_file_progress,
                    word_copyedit=_copyedit_word if careful else None,
                )
                elapsed = time.perf_counter() - t0
                prog.progress(1.0, text="Done.")

                stamp = time.strftime("%d%b%Y_%H%M%S")
                zip_name = f"Turnitink_Humanized_Docs_{stamp}.zip"
                st.session_state.doc_batch = (upload_sig, zip_name, zip_bytes, results, total_changes, elapsed)
                st.rerun()

        if batch:
            _, zip_name, zip_bytes, results, total_changes, elapsed = batch
            completed = sum(not r.untouched for r in results)
            revised = sum(not r.untouched and r.status != "Reviewed · no edits applied" for r in results)
            direct = single and formats[0] != "ZIP archive"
            word_review = [
                {"File": result.name, "Document area": label, "Paragraphs inspected": counts.scanned,
                 "Paragraphs reviewed": counts.reviewed, "Paragraphs revised": counts.revised,
                 "Paragraphs protected/non-prose": counts.excluded,
                 "Chunks reviewed": counts.chunks}
                for result in results for label, counts in getattr(result, "coverage", {}).items()
            ]
            problems = [r for r in results if r.error]
            if problems:
                st.error("Some files could not be processed and were preserved unchanged:\n"
                         + "\n".join(f"- {r.name}: {r.error}" for r in problems))
            st.caption(AUTHORSHIP_NOTE)
            if direct and revised:
                if careful:
                    st.success("Document copyedited successfully!")
                else:
                    st.success("Document humanized successfully!")
            elif revised:
                st.success(f"{revised} document / archive item(s) processed successfully!")
            elif completed:
                st.info("Review complete. No edits were applied.")
            else:
                st.warning("No documents were humanized. See the breakdown below.")
            if direct and careful and word_review:
                chunks_reviewed = sum(row["Chunks reviewed"] for row in word_review)
                paragraphs_reviewed = sum(row["Paragraphs reviewed"] for row in word_review)
                paragraphs_revised = sum(row["Paragraphs revised"] for row in word_review)
                st.caption(f"Careful copyedit · {chunks_reviewed:,} chunks reviewed · "
                           f"{paragraphs_revised:,} of {paragraphs_reviewed:,} paragraphs revised · "
                           f"{total_changes:,} edits applied")
                if not paragraphs_reviewed or paragraphs_revised / paragraphs_reviewed < 0.05:
                    st.warning(
                        "Careful copyedit is a light proofing pass and changed very little of this "
                        "document. Switch Word editing mode to Standard rewrite, then click "
                        "Revise again for full humanization."
                    )
            if direct and completed:
                result = results[0]
                extension = "." + result.output_name.rsplit(".", 1)[-1]
                document_label = {"DOCX": "Word Document", "Excel": "Excel Workbook"}.get(
                    formats[0], "Document"
                )
                st.download_button(
                    f"Download Humanized {document_label} ({extension})",
                    data=result.data, file_name=result.output_name,
                    mime=mimetypes.guess_type(result.output_name)[0] or "application/octet-stream",
                    type="primary",
                )
            elif not direct:
                st.download_button(
                    "Download results (.zip)",
                    data=zip_bytes, file_name=zip_name, mime="application/zip",
                    type="primary",
                )
            with st.expander("Processed files", expanded=not direct or not completed):
                st.dataframe({
                    "Filename": [r.name for r in results],
                    "Word count": [f"{r.words:,}" if r.words else "—" for r in results],
                    "Status": ["Ready to download" if direct and r.status == "Ready in ZIP"
                               else r.status for r in results],
                }, hide_index=True, width="stretch")
            if word_review:
                with st.expander("Word document coverage", expanded=direct):
                    st.caption(
                        "Every paragraph in the document body, tables, headers, footers and notes "
                        "is scanned. Eligible prose chunks are reviewed word-by-word. Protected "
                        "references, fields, hidden text, headings, layout-only paragraphs and "
                        "very short non-prose are counted as protected/non-prose rather than "
                        "silently skipped. Word’s page count can change when it lays out revised text."
                    )
                    st.dataframe(word_review, hide_index=True, width="stretch")
                if direct and formats[0] == "DOCX":
                    scanned = sum(row["Paragraphs inspected"] for row in word_review)
                    reviewed = sum(row["Paragraphs reviewed"] for row in word_review)
                    revised_paragraphs = sum(row["Paragraphs revised"] for row in word_review)
                    excluded = sum(row["Paragraphs protected/non-prose"] for row in word_review)
                    chunks = sum(row["Chunks reviewed"] for row in word_review)
                    st.success(
                        f"Exhaustive Word review complete: {scanned:,} paragraphs scanned, "
                        f"{reviewed:,} prose paragraphs and {chunks:,} prose chunks checked, "
                        f"{revised_paragraphs:,} paragraphs revised. "
                        f"{excluded:,} protected/non-prose paragraphs were left unchanged. "
                        "The revised DOCX package passed its integrity check."
                    )
            previews = [r for r in results if r.preview_before]
            if previews:
                with st.expander("Preview document changes"):
                     index = st.selectbox("Preview file", range(len(previews)),
                                          format_func=lambda i: f"{i + 1}. {previews[i].name}")
                     preview = previews[index]
                     pc1, pc2 = st.columns(2)
                     pc1.text_area(
                         "Before",
                         preview.preview_before,
                         height=560,
                         disabled=True,
                         label_visibility="visible",
                         key=f"preview_before_{index}",
                     )
                     pc2.text_area(
                         "After",
                         preview.preview_after,
                         height=560,
                         disabled=True,
                         label_visibility="visible",
                         key=f"preview_after_{index}",
                     )
            with st.expander("Processing summary"):
                m1, m2, m3 = st.columns(3)
                m1.metric("Total Transformations Applied", total_changes)
                m2.metric("Execution Time", f"{elapsed:.2f}s")
                m3.metric("Files Processed", len(results))

    footer()


def page_code():
    from docproc import revise_code_comments

    st.title("Code comments")
    st.caption("Revise prose comments while preserving source strings, directives, and code.")
    languages = {"Python": "py", "JavaScript": "js", "TypeScript": "ts", "C++": "cpp",
                 "Java": "java", "Shell": "sh", "SQL": "sql", "HTML": "html", "R": "r"}
    language = st.selectbox("Language", list(languages))
    src = st.text_area("Source code", height=240, placeholder="Paste source code with comments.")
    suffix = languages[language]
    source_key = (suffix, src)
    run = st.button("Humanize comments", type="primary")
    if run and not src.strip():
        st.warning("Paste source code to get started.")
    if run and src.strip():
        def revise(text):
            return _engine_humanize(text, 75, {}, [], "conversational")

        try:
            output, reports = revise_code_comments(f"source.{suffix}", src, revise)
        except (ValueError, SyntaxError, EOFError, ImportError) as error:
            st.session_state.pop("code_revision", None)
            st.warning(f"Source left unchanged: {error}")
        else:
            st.session_state.code_revision = (source_key, output, len(reports))
    revision = st.session_state.get("code_revision")
    if revision and revision[0] == source_key:
        _, output, revised_comments = revision
        st.caption(f"{revised_comments:,} comments revised")
        st.code(output, language=None)
        st.download_button("Download source", output, f"source_revised.{suffix}", mime="text/plain")
    footer()


def page_citation():
    from citations import (
        citation_marker, draft_sentences, export_bibtex, export_json,
        insert_citation, make_reference,
    )

    st.title("Citations")
    st.caption("Build citations and exports from sources you’ve verified, then insert them into a draft.")
    references = st.session_state.setdefault("references", [])
    with st.form("add_reference"):
        authors = st.text_input("Authors", placeholder="Family, Given; Family, Given",
                                help="Separate authors with semicolons. Enter organisation names as written.")
        title = st.text_input("Title")
        left, right = st.columns([1, 3])
        year = left.text_input("Year", max_chars=4)
        publication = right.text_input("Journal (optional)")
        doi = st.text_input("DOI (optional)")
        if st.form_submit_button("Add reference", type="primary"):
            try:
                reference = make_reference(authors, title, year, publication, doi, {ref.key for ref in references})
            except ValueError as error:
                st.warning(str(error))
            else:
                references.append(reference)
    if references:
        if st.button("Remove last reference"):
            references.pop()
            st.session_state.pop("cited_draft", None)
            st.rerun()
        st.dataframe([
            {"Title": ref.title, "Author–date": ref.citation, "Numbered": f"[{index}]",
             "LaTeX": rf"\cite{{{ref.key}}}"}
            for index, ref in enumerate(references, 1)
        ], hide_index=True)
        bib, structured = st.columns(2)
        bib.download_button("Download BibTeX", export_bibtex(references), "references.bib", mime="text/plain")
        structured.download_button("Download JSON", export_json(references), "references.json",
                                   mime="application/json")

    st.divider()
    st.subheader("Insert a citation into a draft")
    st.caption("Insert a verified reference at the end of a chosen sentence. No placeholder references are generated.")
    if not references:
        st.info("Add a verified reference above to insert in-text citations.")
    else:
        styles = {"Author–date": "author-date", "Numbered": "numbered", "LaTeX": "latex"}
        ref_index = st.selectbox(
            "Reference to cite", range(len(references)),
            format_func=lambda index: f"{references[index].citation} — {references[index].title}",
        )
        reference = references[ref_index]
        style_label = st.radio("Citation style", list(styles), horizontal=True, key="citation_style")
        style = styles[style_label]
        marker = citation_marker(reference, style, number=ref_index + 1)
        st.caption(f"Marker to insert: `{marker}`")
        uploaded_draft = st.file_uploader(
            "Load a text draft (optional)", type=["txt", "md", "markdown"],
            key="citation_upload",
            help="Upload a UTF-8 text file to fill the draft box below. You can edit it before inserting.",
        )
        if uploaded_draft is not None:
            loaded_key = (uploaded_draft.file_id, uploaded_draft.name, len(uploaded_draft.getvalue()))
            if st.session_state.get("citation_loaded_file") != loaded_key:
                try:
                    loaded_text = uploaded_draft.getvalue().decode("utf-8-sig")
                except UnicodeDecodeError:
                    st.warning("Upload a UTF-8 text file.")
                else:
                    st.session_state.citation_draft = loaded_text
                    st.session_state.citation_loaded_file = loaded_key
        draft = st.text_area(
            "Draft to cite", key="citation_draft", height=180,
            placeholder="Paste the paragraph or draft that should receive the citation.",
        )
        sentences = draft_sentences(draft)
        if not sentences:
            st.caption("Paste a draft to choose a sentence.")
        else:
            sentence_index = st.selectbox(
                "Insert at the end of", range(len(sentences)),
                format_func=lambda index: (
                    f"{index + 1}. {sentences[index][:100]}"
                    f"{'…' if len(sentences[index]) > 100 else ''}"
                ),
            )
            if st.button("Insert citation", type="primary"):
                try:
                    cited, used_marker, inserted = insert_citation(
                        draft, reference, style, sentence_index, number=ref_index + 1,
                    )
                except ValueError as error:
                    st.warning(str(error))
                else:
                    st.session_state.cited_draft = (
                        (draft, used_marker, style, sentence_index), cited, used_marker, inserted,
                    )
            saved = st.session_state.get("cited_draft")
            signature = (draft, marker, style, sentence_index)
            if saved and saved[0] == signature:
                _, cited, used_marker, inserted = saved
                if inserted:
                    st.success(f"Inserted {used_marker} at the end of sentence {sentence_index + 1}.")
                    st.text_area("Draft with citation", cited, height=180, disabled=True)
                    st.download_button("Download cited draft (.txt)", cited, "cited_draft.txt",
                                       mime="text/plain", type="primary")
                else:
                    st.info(f"{used_marker} already appears in that sentence. The draft was not changed.")
    footer()


def _clear_similarity():
    for key in ("similarity_a", "similarity_b", "comparison"):
        st.session_state.pop(key, None)


def page_similarity():
    import similarity

    st.title("Compare documents")
    st.caption(
        "Measure shared wording, 5-gram overlap, Winnowing fingerprints, TF-IDF weighting, "
        "LCS sequence overlap and matching passages. These are pairwise text metrics, not an originality verdict."
    )
    a_col, b_col = st.columns(2)
    with a_col:
        a = st.text_area("Document A", height=180, key="similarity_a",
                         placeholder="Paste the first document or passage.")
    with b_col:
        b = st.text_area("Document B", height=180, key="similarity_b",
                         placeholder="Paste the second document or passage.")
    compare_col, clear_col, _ = st.columns([1, 1, 2])
    compare = compare_col.button("Compare passages", type="primary", width="stretch")
    clear_col.button("Clear comparison", width="stretch", on_click=_clear_similarity,
                     disabled=not (a or b or "comparison" in st.session_state))
    if compare:
        t0 = time.perf_counter()
        result = similarity.compare_documents(a, b)
        elapsed = time.perf_counter() - t0
        st.session_state.comparison = ((a, b), result, elapsed)
    saved = st.session_state.get("comparison")
    if saved and saved[0] == (a, b):
        comparison, elapsed = saved[1], saved[2]
        if comparison is None:
            st.warning("Enter passages that contain words in both fields.")
        else:
            first, second, third = st.columns(3)
            first.metric("Shared vocabulary", f"{comparison.vocabulary:.1%}",
                         help="Shared unique words divided by all unique words in both documents.")
            second.metric("Word-frequency cosine", f"{comparison.frequency:.1%}",
                          help="Cosine similarity of the word counts.")
            third.metric("TF-IDF cosine", f"{comparison.tfidf:.1%}",
                         help="Cosine similarity of TF-IDF weighted word vectors across the two documents.")
            fourth, fifth, sixth = st.columns(3)
            fourth.metric(
                "5-gram overlap",
                "—" if comparison.five_gram is None else f"{comparison.five_gram:.1%}",
                help="Jaccard overlap of distinct five-word sequences. Requires at least five words in each document.",
            )
            fifth.metric(
                "Winnowing fingerprints",
                "—" if comparison.winnowing is None else f"{comparison.winnowing:.1%}",
                help="Jaccard overlap of Winnowing fingerprints (minimum hashes of sliding 5-word shingles).",
            )
            sixth.metric("LCS match", f"{comparison.lcs:.1%}",
                         help="Longest common subsequence of words divided by the longer document length.")
            st.info(
                f"**{comparison.band}** · {comparison.words_a:,} words in Document A · "
                f"{comparison.words_b:,} words in Document B · {elapsed:.2f}s"
            )
            st.caption("The band summarizes the 5-gram, Winnowing, TF-IDF and LCS measures. "
                       "It is not a plagiarism, authorship or AI-detection verdict.")
            if comparison.matches:
                st.markdown("#### Matching passages")
                st.dataframe([
                    {"#": index, "Words": match.words,
                     "Coverage of shorter document": f"{match.coverage:.1f}%",
                     "Document A": match.text_a, "Document B": match.text_b}
                    for index, match in enumerate(comparison.matches, 1)
                ], hide_index=True, width="stretch")
            if comparison.phrases:
                with st.expander("View matching 5-word phrases"):
                    st.code("\n".join(comparison.phrases), language=None)
            st.download_button(
                "Download comparison report",
                similarity.report_text(a, b, comparison, elapsed),
                "similarity-report.txt",
                mime="text/plain",
            )
    footer()


# ----------------------------------------------------------------------------
# Router
# ----------------------------------------------------------------------------
page = st.session_state.page
if page == "home":
    page_home()
elif page == "remover":
    page_remover()
elif page == "code":
    page_code()
elif page == "citation":
    page_citation()
elif page == "similarity":
    page_similarity()
