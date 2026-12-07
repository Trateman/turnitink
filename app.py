"""TurnitInk writing studio, built with Streamlit."""

import difflib
import mimetypes
import re
import time

import streamlit as st

st.set_page_config(
    page_title="TurnitInk — Writing Studio",
    page_icon="✒️",
    layout="wide",
    initial_sidebar_state="collapsed",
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
    background: linear-gradient(120deg, #213041, #18212d 68%);
    border: 1px solid #394554;
    border-top: 2px solid #d9b674;
    border-radius: 1rem;
    padding: clamp(1rem, 2.5vw, 2rem) clamp(1.25rem, 4vw, 2.75rem);
}
.studio-hero .eyebrow, .studio-brand {
    color: #e7c585;
    font-size: .78rem;
    font-weight: 700;
    letter-spacing: .16em;
    text-transform: uppercase;
}
.studio-hero h1 {
    color: #f5f1e9;
    font: 500 clamp(2rem, 5vw, 3.65rem)/1.05 Georgia, serif;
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
button:focus-visible, a:focus-visible { outline: 2px solid #e7c585; outline-offset: 2px; }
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
    background: #1b2430;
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
    for key in ("last_source", "last_report", "last_stats", "last_elapsed"):
        st.session_state.pop(key, None)

# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<p class="studio-brand">✒ TurnitInk</p>', unsafe_allow_html=True)
    st.caption("Writing studio")
    nav = [
        ("remover", "Humanizer"),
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
            use_container_width=True,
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


def highlight_diff(original: str, revised: str) -> str:
    """Colored inline diff: Modified=yellow, Added=green, Reordered=blue, pruned=red."""
    import html as _html

    ow, rw = original.split(), revised.split()
    sm = difflib.SequenceMatcher(
        None, [w.lower() for w in ow], [w.lower() for w in rw], autojunk=False
    )
    parts = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        out_chunk = _html.escape(" ".join(rw[j1:j2]))
        in_chunk = _html.escape(" ".join(ow[i1:i2]))
        if tag == "equal" and out_chunk:
            parts.append(out_chunk)
        elif tag == "replace" and out_chunk:
            parts.append(f'<span class="hl-mod">{out_chunk}</span>')
        elif tag == "insert" and out_chunk:
            parts.append(f'<span class="hl-add">{out_chunk}</span>')
        elif tag == "delete" and in_chunk:
            parts.append(f'<span class="hl-del">{in_chunk}</span>')
    html = " ".join(parts)
    # Reordered: sentences present in both but at a different position -> blue
    in_sents = [s.strip().lower() for s in re.split(r"(?<=[.!?])\s+", original) if s.strip()]
    out_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", revised) if s.strip()]
    for idx, s in enumerate(out_sents):
        low = s.lower()
        if low in in_sents and in_sents.index(low) != idx:
            esc = _html.escape(s)
            if esc in html:  # fully-equal sentences appear verbatim in the html
                html = html.replace(esc, f'<span class="hl-reo">{esc}</span>', 1)
    return html


def word_count(text: str) -> tuple[int, int]:
    return len(text.split()), len(text)


def rewrite_stats(before: str, after: str) -> dict:
    """Match the original's result stats: % rewritten, sentences modified, pruned."""
    bw = [w.lower() for w in before.split()]
    aw = [w.lower() for w in after.split()]
    sm = difflib.SequenceMatcher(None, bw, aw, autojunk=False)
    changed = sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")
    bs = [s for s in re.split(r"(?<=[.!?])\s+", before) if s.strip()]
    as_ = [s for s in re.split(r"(?<=[.!?])\s+", after) if s.strip()]
    sm2 = difflib.SequenceMatcher(
        None, [s.lower() for s in bs], [s.lower() for s in as_], autojunk=False
    )
    modified = sum(j2 - j1 for tag, _i1, _i2, j1, j2 in sm2.get_opcodes() if tag in ("replace", "insert"))
    pruned = sum(i2 - i1 for tag, i1, i2, _j1, _j2 in sm2.get_opcodes() if tag == "delete")
    return {
        "pct": round(100 * changed / max(1, len(aw)), 1),
        "changed_words": changed,
        "total_words": len(aw),
        "modified": modified,
        "total_sents": len(as_),
        "pruned": pruned,
    }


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


def page_remover():
    st.markdown(
        """
<div class="studio-hero">
  <span class="eyebrow">TurnitInk / Writing Studio</span>
  <h1>Polish your prose.</h1>
  <p>Revise English text and documents. Review edits before you download.</p>
</div>
""",
        unsafe_allow_html=True,
    )
    with st.container(key="studio_settings", border=True):
        tone, strength = st.columns(2)
        style_preset = tone.selectbox(
            "Writing style", ["Conversational", "Academic", "Casual"],
            help="Choose the tone for both pasted text and uploaded documents.",
        )
        intensity = strength.slider(
            "Rewrite intensity", 0, 100, 75,
            help="Higher values make optional edits more frequent.",
        )

    with st.expander("Advanced settings"):
        protected_raw = st.text_input(
            "Protected terms (comma-separated)",
            placeholder="e.g. calibration, uncertainty",
            help="These terms are excluded from synonym swapping.",
        )
        cols = st.columns(3)
        toggle_names = [
            "Synonym Swapping", "Phrase Rewriting", "Determiner Swapping",
            "Sentence Fusion", "Transition Injection", "Clause & Word Reorder",
            "Discourse Rotation", "Contractions Swapping", "N-Gram Chain Breaking",
            "Relative-Clause Trim",
        ]
        flags = {}
        for i, name in enumerate(toggle_names):
            with cols[i % 3]:
                flags[name] = st.toggle(name, value=True)

    protected = protected_raw.split(",") if protected_raw else []
    style_key = style_preset.lower()
    tab_direct, tab_doc = st.tabs(["Direct text", "Document / Batch ZIP"])

    with tab_direct:
        with st.container(key="studio_editor"):
            ta_left, ta_right = st.columns(2, gap="medium")
        with ta_left:
            original = st.text_area(
                "Original draft",
                key="original_text",
                height=260,
                placeholder="Paste or type the English text you’d like to revise.",
            )
            w, ch = word_count(original)
            st.caption(f"{w:,} words · {ch:,} characters")
            b1, b2 = st.columns(2)
            with b1:
                run = st.button("Humanize text", type="primary", use_container_width=True)
            with b2:
                st.button("Clear draft", use_container_width=True, on_click=_clear_all,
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
                    st.session_state.last_stats = rewrite_stats(original, result)
        with ta_right:
            result = st.session_state.humanized_result
            stats = st.session_state.get("last_stats")
            st.text_area(
                "Revised draft", value=result, height=260, disabled=True,
                placeholder="Your revision will appear here after you humanize your draft.",
            )
            if result:
                hw, hc = word_count(result)
                st.caption(f"{hw:,} words · {hc:,} characters")
                st.download_button("Download revised text", result, "turnitink-revision.txt",
                                   mime="text/plain", use_container_width=True)
                if original != st.session_state.get("last_source", original):
                    st.info("Your draft has changed. Humanize again to update the revision.")
                if stats and st.toggle("Highlight changes"):
                    st.caption("Yellow: modified · Green: added · Blue: reordered · Strikethrough: removed")
                    st.markdown(
                        '<div class="revision-diff">'
                        + highlight_diff(st.session_state.get("last_source", original), result)
                        + "</div>", unsafe_allow_html=True,
                    )
            else:
                st.caption("Review and download your revised draft here.")

        rep = st.session_state.get("last_report")
        if result and rep and rep.after and stats:
            st.markdown("#### Revision summary")
            s1, s2, s3 = st.columns(3)
            s1.metric("Edits applied", len(rep.changes))
            s2.metric("Elapsed time", f"{st.session_state.get('last_elapsed', 0):.2f}s")
            s3.metric("Words revised", f"{stats['pct']}%")
            with st.expander("Transformation details"):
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
        upload_sig = tuple(u.file_id for u in uploads)
        batch = st.session_state.get("doc_batch")
        if batch and batch[0] != upload_sig:
            del st.session_state.doc_batch
            batch = None

        if uploads:
            done = batch is not None and any(not r.untouched for r in batch[3])
            single = len(uploads) == 1
            status = "Results ready" if done else "Ready to process"
            st.caption(f"{len(uploads)} {'file' if single else 'files'} selected · {status}")
            formats = []
            for u in uploads:
                blob = u.getvalue()
                fmt = docproc.detect_format(u.name, blob)
                formats.append(fmt)
                st.text(f"{u.name} · {fmt}")

            if done:
                btn_label = "Re-process & Humanize Document" if single else "Re-process & Humanize Documents"
            elif single:
                btn_label = "Process & Humanize Document"
            else:
                btn_label = f"Process & Humanize All {len(uploads)} Documents"
            with st.container(key="studio_document_actions"):
                process_col, clear_col = st.columns([2, 1])
                process = process_col.button(btn_label, type="primary", use_container_width=True)
                clear = clear_col.button("Clear uploads", key="doc_clear", use_container_width=True)
            if clear:
                st.session_state.pop("doc_batch", None)
                st.session_state.doc_upload_version = st.session_state.get("doc_upload_version", 0) + 1
                st.rerun()

            if process:
                def _hz(text):
                    return _engine_humanize(text, intensity, flags, protected, style_key)

                prog = st.progress(0.0, text="Processing document(s)... Please wait...")

                def _file_progress(i, n, fname, stage):
                    prog.progress(i / max(1, n),
                                  text=f"[{i + 1}/{n}] {fname}: {stage}...")

                t0 = time.perf_counter()
                payload = [(u.name, u.getvalue()) for u in uploads]
                zip_bytes, results, total_changes = docproc.process_files(
                    payload, _hz, progress=_file_progress)
                elapsed = time.perf_counter() - t0
                prog.progress(1.0, text="Done.")

                stamp = time.strftime("%d%b%Y_%H%M%S")
                zip_name = f"Turnitink_Humanized_Docs_{stamp}.zip"
                st.session_state.doc_batch = (upload_sig, zip_name, zip_bytes, results, total_changes, elapsed)
                st.rerun()

        if batch:
            _, zip_name, zip_bytes, results, total_changes, elapsed = batch
            completed = sum(not r.untouched for r in results)
            direct = single and formats[0] != "ZIP archive"
            if direct and completed:
                st.success("Document humanized successfully!")
            elif completed:
                st.success(f"{completed} document / archive item(s) humanized successfully!")
            else:
                st.warning("No documents were humanized. See the breakdown below.")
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
                    "Status": ["Ready to download" if direct and not r.untouched else r.status for r in results],
                }, hide_index=True, use_container_width=True)
            preview = next((r for r in results if r.preview_before), None)
            if preview:
                with st.expander("Preview document changes"):
                    pc1, pc2 = st.columns(2)
                    pc1.markdown("**Before**")
                    pc1.code(preview.preview_before, language=None)
                    pc2.markdown("**After**")
                    pc2.code(preview.preview_after, language=None)
            with st.expander("Processing summary"):
                m1, m2, m3 = st.columns(3)
                m1.metric("Total Transformations Applied", total_changes)
                m2.metric("Execution Time", f"{elapsed:.2f}s")
                m3.metric("Files Processed", len(results))

    footer()


def page_code():
    st.title("Code comments")
    st.caption("Revise comments marked with `#`.")
    src = st.text_area("Source code", height=240, placeholder="Paste code with # comments.")
    if st.button("Humanize comments", type="primary", disabled=not src.strip()):
        def repl(m):
            out, _ = _engine_humanize(
                m.group(1), 75,
                {"Synonym Swapping": True, "Contractions Swapping": True},
                [], "conversational",
            )
            return "# " + out
        out = re.sub(r"#\s*(.+)", repl, src)
        st.code(out, language=None)
    footer()


def page_citation():
    st.title("Citations")
    st.info("Citation insertion and export are not available yet.")
    footer()


def page_similarity():
    st.title("Compare documents")
    st.caption("Compare how many unique words two passages share.")
    a_col, b_col = st.columns(2)
    with a_col:
        a = st.text_area("Document A", height=150)
    with b_col:
        b = st.text_area("Document B", height=150)
    if st.button("Compare passages", type="primary", disabled=not (a.strip() and b.strip())):
        ta, tb = set(a.lower().split()), set(b.lower().split())
        jaccard = len(ta & tb) / max(1, len(ta | tb))
        st.metric("Jaccard Similarity", f"{jaccard:.1%}")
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
