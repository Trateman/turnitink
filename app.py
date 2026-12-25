"""TurnitInk writing studio, built with Streamlit."""

import math
import mimetypes
import re
import time
import unicodedata
from collections import Counter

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
    if draft_key.startswith("edit_rule_") or draft_key in {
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
        tone, strength, lock = st.columns([3, 4, 3])
        style_preset = tone.selectbox(
            "Writing style", ["Conversational", "Academic", "Casual"], key="style",
            help="Choose the tone for both pasted text and uploaded documents.",
        )
        st.session_state.setdefault("intensity", 75)
        intensity = strength.slider(
            "Rewrite intensity", 0, 100, key="intensity",
            help="Higher values make optional edits more frequent.",
        )
        lock.toggle("Keep word count", key="keep_count",
                    help="Skip automatic edits that change the number of whitespace-separated words in a line or Word chunk.")

    with st.expander("Advanced settings"):
        protected_raw = st.text_input(
            "Protected terms (comma-separated)",
            key="protected_terms",
            placeholder="e.g. calibration, uncertainty",
            help="Terms and phrases to preserve during rewriting.",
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
                label = {"N-Gram Chain Breaking": "Simplify dashes", "Clause & Word Reorder": "Vary sentence structure",
                         "Discourse Rotation": "Add closing phrases"}.get(name, name)
                rule_key = f"edit_rule_{i}"
                st.session_state.setdefault(rule_key, name not in {"Transition Injection", "Discourse Rotation"})
                flags[name] = st.toggle(label, key=rule_key)

    flags["Keep word count"] = st.session_state.keep_count
    protected = protected_raw.split(",") if protected_raw else []
    style_key = style_preset.lower()
    settings = (style_key, intensity, protected_raw, tuple(flags.items()))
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
                run = st.button("Revise draft", type="primary", use_container_width=True)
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
                                   mime="text/plain", use_container_width=True, disabled=not result.strip())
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
        formats = [docproc.detect_format(u.name, u.getvalue()) for u in uploads]
        careful = False
        if any(fmt in {"DOCX", "ZIP archive"} for fmt in formats):
            careful = st.radio(
                "Word editing mode",
                ["Careful manuscript edit", "Standard rewrite"],
                horizontal=True,
                help="Careful editing focuses on clarity and checks each proposed edit. "
                     "Standard rewriting uses the writing style and intensity above.",
            ) == "Careful manuscript edit"
            if careful:
                st.caption("Word files use a focused copyedit with checks for citations, figures and qualifiers. "
                           "Bibliographies are left intact.")
        upload_sig = (tuple(u.file_id for u in uploads), careful, settings)
        batch = st.session_state.get("doc_batch")
        if batch and batch[0] != upload_sig:
            del st.session_state.doc_batch
            batch = None

        if uploads:
            done = batch is not None and any(not r.untouched for r in batch[3])
            single = len(uploads) == 1
            status = "Results ready" if done else "Ready to process"
            st.caption(f"{len(uploads)} {'file' if single else 'files'} selected · {status}")
            for u, fmt in zip(uploads, formats):
                st.text(f"{u.name} · {fmt}")

            if done:
                btn_label = "Revise again"
            elif single:
                btn_label = "Revise document"
            else:
                btn_label = f"Revise {len(uploads)} documents"
            with st.container(key="studio_document_actions"):
                process_col, clear_col = st.columns([2, 1])
                process = process_col.button(btn_label, type="primary", use_container_width=True)
                clear = clear_col.button("Clear uploads", key="doc_clear", use_container_width=True)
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
                payload = [(u.name, u.getvalue()) for u in uploads]
                zip_bytes, results, total_changes = docproc.process_files(
                    payload, _hz, progress=_file_progress,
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
                 "Chunks reviewed": counts.chunks}
                for result in results for label, counts in getattr(result, "coverage", {}).items()
            ]
            if direct and revised:
                st.success("Document humanized successfully!")
            elif revised:
                st.success(f"{revised} document / archive item(s) humanized successfully!")
            elif completed:
                st.info("Review complete. No edits were applied.")
            else:
                st.warning("No documents were humanized. See the breakdown below.")
            if direct and careful and word_review:
                chunks_reviewed = sum(row["Chunks reviewed"] for row in word_review)
                st.caption(f"Careful manuscript edit · {chunks_reviewed:,} chunks reviewed · "
                           f"{total_changes:,} edits applied")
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
                }, hide_index=True, use_container_width=True)
            if word_review:
                with st.expander("Word document coverage", expanded=direct):
                    st.caption(
                        "TurnitInk inspects the document’s text areas in full. Reviewed paragraphs "
                        "contain eligible prose; revised paragraphs received at least one edit. "
                        "Word’s page count can change when it lays out the revised text."
                    )
                    st.dataframe(word_review, hide_index=True, use_container_width=True)
            previews = [r for r in results if r.preview_before]
            if previews:
                with st.expander("Preview document changes"):
                    index = st.selectbox("Preview file", range(len(previews)),
                                         format_func=lambda i: f"{i + 1}. {previews[i].name}")
                    preview = previews[index]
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
    from citations import export_bibtex, export_json, make_reference

    st.title("Citations")
    st.caption("Build citations and exports from sources you’ve verified.")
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
    footer()


def page_similarity():
    st.title("Compare documents")
    st.caption("Compare shared vocabulary, word frequencies, and exact phrases.")
    a_col, b_col = st.columns(2)
    with a_col:
        a = st.text_area("Document A", height=150)
    with b_col:
        b = st.text_area("Document B", height=150)
    if st.button("Compare passages", type="primary"):
        st.session_state.comparison = ((a, b), _compare_passages(a, b))
    saved = st.session_state.get("comparison")
    if saved and saved[0] == (a, b):
        comparison = saved[1]
        if comparison is None:
            st.warning("Enter passages that contain words.")
        else:
            vocabulary, frequency, phrase_overlap, matches = comparison
            first, second, third = st.columns(3)
            first.metric("Shared vocabulary", f"{vocabulary:.1%}",
                         help="Shared unique words divided by all unique words in both passages.")
            second.metric("Word-frequency similarity", f"{frequency:.1%}",
                          help="Cosine similarity of the word counts.")
            third.metric("Shared 5-word phrases", "—" if phrase_overlap is None else f"{phrase_overlap:.1%}",
                         help="Overlap of distinct 5-word sequences. Requires five words in each passage.")
            if matches:
                with st.expander("View matching phrases"):
                    st.code("\n".join(matches), language=None)
    footer()


def _compare_passages(a, b):
    words = [
        re.findall(r"[^\W_]+(?:'[^\W_]+)*", unicodedata.normalize("NFKC", text).casefold().replace("’", "'"))
        for text in (a, b)
    ]
    left, right = map(Counter, words)
    if not left or not right:
        return None
    shared = left.keys() & right.keys()
    vocabulary = len(shared) / len(left.keys() | right.keys())
    magnitude = math.sqrt(sum(n * n for n in left.values()) * sum(n * n for n in right.values()))
    frequency = sum(left[word] * right[word] for word in shared) / magnitude
    a_phrases, b_phrases = [
        {" ".join(tokens[index:index + 5]) for index in range(len(tokens) - 4)}
        for tokens in words
    ]
    matching = a_phrases & b_phrases
    overlap = len(matching) / len(a_phrases | b_phrases) if a_phrases and b_phrases else None
    return vocabulary, frequency, overlap, sorted(matching)[:20]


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
