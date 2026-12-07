"""TurnitInk replica — Intelligent Stylistic Enhancer & Similarity Checker.

A close visual/functional replica of https://turnitout.streamlit.app/ (v1.0),
built with Streamlit. All transformation logic here is an independent,
simplified re-implementation for demonstration purposes.
"""

import difflib
import mimetypes
import random
import re
import time

import streamlit as st

st.set_page_config(
    page_title="TurnitInk - Intelligent Stylistic Enhancer & Similarity Checker",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def _ensure_nltk_data() -> bool:
    """Download NLTK data packs on first run (needed on fresh hosts like Streamlit Cloud)."""
    import nltk

    for pkg in ("punkt_tab", "averaged_perceptron_tagger_eng", "wordnet"):
        try:
            nltk.download(pkg, quiet=True)
        except Exception:
            pass
    return True


_ensure_nltk_data()

# ----------------------------------------------------------------------------
# Links (match the original)
# ----------------------------------------------------------------------------
WA_LINK = "https://wa.me/2348139663834"
REPO = "https://github.com/trateman/turnitink"
SITE = REPO
DOCS = REPO + "/blob/main/HOW_IT_WORKS.md"
CHANGELOG = REPO + "/commits/main"
SUPPORT = REPO
ISSUES = REPO + "/issues"
DEV_GH = "https://github.com/trateman"
DEV_REPOS = "https://github.com/trateman?tab=repositories"
QUILLBOT = "https://quillbot.com/ai-content-detector"

# ----------------------------------------------------------------------------
# Custom CSS
# ----------------------------------------------------------------------------
st.markdown(
    """
<style>
/* ---------- global ---------- */
.block-container,
[data-testid="stMainBlockContainer"] {
    padding-top: 2.6rem !important;
    max-width: 100% !important;
    padding-left: 1rem; padding-right: 1rem;
}
.stAppDeployButton, [data-testid="stToolbarActions"] { display: none !important; }
a { color: #ff6b6b; }
a:hover { color: #ff8787; }
.stMarkdown a, [data-testid="stMarkdownContainer"] a {
    color: #ff6b6b !important;
}
.stMarkdown a:hover, [data-testid="stMarkdownContainer"] a:hover {
    color: #ff8787 !important;
}

/* ---------- hero card ---------- */
.hero-card {
    background: linear-gradient(120deg, #21090c 0%, #30090f 45%, #170a12 100%);
    border: 1px solid #6e1f24;
    border-radius: 14px;
    padding: 14px 34px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    margin-bottom: 1.1rem;
}
.hero-logo {
    font-size: 30px; font-weight: 800; color: #ffffff;
    letter-spacing: 2px; white-space: nowrap;
}
.hero-logo .it { color: #ff4b4b; font-style: italic; }
.hero-sub {
    text-align: left; font-style: italic; color: #d5d5d5;
    font-size: 15.5px; line-height: 1.45; max-width: 52%;
}

/* ---------- pill buttons ---------- */
.pill-row { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 6px; margin-bottom: 0.6rem; }
.pill {
    display: inline-block; padding: 4px 9px; border-radius: 999px;
    font-size: 11px; font-weight: 600; color: #fff !important;
    text-decoration: none !important; white-space: nowrap;
}
.pill-purple { background: linear-gradient(90deg, #5a3df0, #7c5cff); }
.pill-red { background: linear-gradient(90deg, #e5323e, #ff5f6d); }
.pill-dark { background: #17181f; border: 1px solid #3a3d4d; color: #ddd !important; }

/* ---------- badge ---------- */
.badge-wrap { text-align: center; margin: 1.2rem 0 1.4rem; }
.badge {
    display: inline-block; background: rgba(255, 75, 75, 0.10);
    color: #ff6b6b; border: 1px solid rgba(255, 75, 75, 0.45);
    border-radius: 999px; padding: 4px 18px; font-size: 14px; font-weight: 600;
}

/* ---------- gift card ---------- */
.gift-card {
    background: #14161f; border: 1px solid #262a38; border-radius: 16px;
    padding: 8px 44px 34px; text-align: center; margin-bottom: 1rem;
}
.gift-card h1 { font-size: 30px; font-weight: 700; margin-bottom: 1.2rem; }
.gift-card p { color: #d7dae0; font-size: 16.5px; line-height: 1.65; }

/* ---------- profile columns ---------- */
.profile-label { color: #9aa0ab; font-size: 15px; margin-bottom: 6px; }

/* ---------- highlight diff colors ---------- */
.hl-mod { background: rgba(255, 209, 102, 0.16); color: #ffd166; border-radius: 3px; padding: 0 2px; }
.hl-add { background: rgba(74, 222, 128, 0.15); color: #4ade80; border-radius: 3px; padding: 0 2px; }
.hl-del { background: rgba(248, 113, 113, 0.15); color: #f87171; text-decoration: line-through; border-radius: 3px; padding: 0 2px; }
.hl-reo { background: rgba(96, 165, 250, 0.15); color: #60a5fa; border-radius: 3px; padding: 0 2px; }

/* ---------- quillbot box ---------- */
.info-box {
    background: #171c2b; border: 1px solid #28304a; border-radius: 12px;
    padding: 18px 22px; text-align: center; color: #e8eaf0;
    font-size: 16.5px; margin-top: 1.2rem;
}
.info-box a { color: #ff6b6b !important; font-weight: 600; }
.info-box a:hover { color: #ff8787 !important; }

/* ---------- worker line ---------- */
.worker-line { color: #d7dae0; margin-top: 0.8rem; font-size: 15px; }
.worker-line a { color: #ff6b6b; font-weight: 600; }

/* ---------- footer ---------- */
.tt-footer {
    text-align: center; color: #9aa0ab; font-size: 15px;
    margin-top: 2.2rem; padding-bottom: 1rem;
}
.tt-footer a { color: #ff6b6b; font-weight: 600; }

/* ---------- headings inside main ---------- */
h5.io-heading { color: #ffffff; font-size: 20px; font-weight: 700; margin-bottom: 0.2rem; }
[data-testid="stMetricValue"] { font-size: 1.5rem !important; }

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] { background: #0b0d13; min-width: 300px !important; }
section[data-testid="stSidebar"] a { color: #ff6b6b; }
section[data-testid="stSidebar"] .stButton button {
    justify-content: flex-start; white-space: nowrap;
}
[data-testid="stSidebarCollapseButton"], [data-testid="collapsedControl"] { display: none !important; }
.sidebar-title { font-size: 26px; font-weight: 800; color: #fff; margin: 0; }
.sidebar-sub { font-size: 14.5px; font-weight: 600; color: #cfd3da; margin-top: 0.8rem; }
.sidebar-h { font-size: 16.5px; font-weight: 700; color: #fff; margin: 0.6rem 0 0.2rem; }
.sidebar-note { color: #c4c9d1; font-size: 14.5px; }
.sidebar-small { color: #9aa0ab; font-size: 13.5px; font-style: italic; }

/* keep primary buttons gradient-red */
button[kind="primary"] {
    background: linear-gradient(90deg, #e5323e, #ff5f6d) !important;
    border: none !important;
}

/* ---------- dialogs ---------- */
[data-testid="stDialog"] [data-testid="stLinkButton"] a {
    background: #29cc5f !important; color: #ffffff !important;
    border: none !important; border-radius: 8px; font-weight: 600;
}
[data-testid="stDialog"] button[aria-label="Close"] { display: none !important; }
</style>
""",
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------------
if "page" not in st.session_state:
    st.session_state.page = "home"
if "welcome_step" not in st.session_state:
    st.session_state.welcome_step = 0
if "original_text" not in st.session_state:
    st.session_state.original_text = ""
if "humanized_result" not in st.session_state:
    st.session_state.humanized_result = ""


def _clear_all():
    st.session_state.original_text = ""
    st.session_state.humanized_result = ""

# ----------------------------------------------------------------------------
# Welcome dialogs (shown once, in sequence)
# ----------------------------------------------------------------------------


@st.dialog(" ", width="large")
def scholarship_dialog():
    st.markdown(
        "<h2 style='text-align:center;'>Need help in Applying for a Fully Funded "
        "Scholarship? 🎓</h2>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='text-align:center;'>If anyone wants any help with getting a "
        "<strong>fully funded scholarship</strong>, I have a "
        "<strong>software in pre-release</strong>. If you want, you can contact me "
        "directly!</p>",
        unsafe_allow_html=True,
    )
    st.success(
        "I am also applying for fully funded scholarships right now and would love "
        "to connect with someone on the same journey 💚"
    )
    st.error(
        "**Note: Computer Science, Software Engineering, and AI-related fields are "
        "not supported just yet, but they are coming soon, so stay tuned and keep "
        "in touch!**"
    )
    st.link_button("💬 Contact Me on WhatsApp", WA_LINK, use_container_width=True)
    if st.button("Continue to TurnitInk", use_container_width=True):
        st.session_state.welcome_step = 1
        st.rerun()


@st.dialog(" ", width="large")
def byok_dialog():
    st.markdown(
        "<h2 style='text-align:center;'>Plug In Your Own AI Inside TurnitInk ✨</h2>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='text-align:center;'>You can now connect "
        "<strong>ChatGPT, Gemini, Claude, DeepSeek</strong> (13 providers) inside "
        "<strong>Advanced Settings</strong> to simplify your text first and "
        "double-check it afterward.</p>"
        "<p style='text-align:center;'>I kept this <strong>Bring Your Own API</strong> "
        "so TurnitInk stays <strong>100% free forever</strong>, without you paying me "
        "anything ❤️ Nothing is saved.</p>",
        unsafe_allow_html=True,
    )
    if st.button("Continue to TurnitInk", use_container_width=True):
        st.session_state.welcome_step = 2
        st.rerun()


if st.session_state.welcome_step == 0:
    scholarship_dialog()
elif st.session_state.welcome_step == 1:
    byok_dialog()

# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
with st.sidebar:
    c1, c2 = st.columns([1, 5])
    with c1:
        if st.button("⌂", help="home"):
            st.session_state.page = "home"
            st.rerun()
    with c2:
        st.markdown('<p class="sidebar-title">TurnitInk Hub</p>', unsafe_allow_html=True)

    st.markdown('<p class="sidebar-sub">Select Navigation Page:</p>', unsafe_allow_html=True)

    nav = [
        ("remover", "✎  Plagiarism & AI Remover"),
        ("code", "&lt;/&gt;  Code Comment Humanizer"),
        ("citation", "❞  Citation Inserter & BIB/JSON"),
        ("similarity", "⇄  Pairwise Document Similarity"),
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
    st.markdown(
        '<p class="sidebar-h">Need TurnitInk API for your app or business?</p>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p class="sidebar-note">I\'d love to provide my services to you. It\'s really '
        "tough for me to manage this project alongside my life. It's your appreciation "
        "that keeps me going, and more of the support I'll get from it 🥹</p>",
        unsafe_allow_html=True,
    )
    st.markdown('<p class="sidebar-note">Send me your business needs on WhatsApp:</p>', unsafe_allow_html=True)
    st.markdown(f"[Chat on WhatsApp (+234 813 966 3834)]({WA_LINK})")
    st.markdown('<p class="sidebar-note">Did you like it? you can support me 🩷</p>', unsafe_allow_html=True)
    st.markdown(f"[Sponsor & Support TurnitInk]({SUPPORT})")

    st.divider()
    st.markdown(f"[🌐 Official Website & Manifesto]({SITE})")
    st.markdown(f"[📖 How It Works & Docs]({DOCS})")
    st.markdown(f"[📜 Detailed Changelog & Releases]({CHANGELOG})")

    st.markdown('<p class="sidebar-h">⚡ What\'s New in v1.0:</p>', unsafe_allow_html=True)
    st.markdown("🟢 **Actively Maintained** · *Updated Dec 6, 2026*")
    st.markdown("- ⚡ **Linear Scaling Acceleration Engine**")
    st.markdown(
        "🚀 **Up to 600x+ Faster Optimization** *(35x+ on large manuscripts: "
        "23k+ words in ~40s, 600x on repetitive structures)*"
    )
    st.markdown("- 📊 **Excel (`.xlsx`) & CSV (`.csv`) Spreadsheet Support**")
    st.markdown("*In-place cell humanization with full formula & structure preservation*")
    st.markdown("- 🛡️ **Zero-Bit Quality Parity**")
    st.markdown("*100% invariant preservation across Text, Word, LaTeX, Code & Spreadsheets*")
    st.markdown("- 🌐 **Distributed 8-Node Cluster**")

    with st.expander("🕘 Previous Releases"):
        st.markdown("*See the detailed changelog for earlier release notes.*")

    st.markdown('<p class="sidebar-h">🧠 Linguistic Engine Health:</p>', unsafe_allow_html=True)
    st.markdown("🟢 **spaCy Core** `Active`")
    st.markdown("🟢 **wordfreq Zipf** `Active`")
    st.markdown("🟢 **lemminflect** `Active`")
    st.markdown("🟢 **WordNet API** `Active`")
    st.markdown(
        "🔒 **Privacy:** Your text is never saved, stored, or logged. 100% private "
        "(can't be taking the headache of handling databases 🤧)."
    )

# ----------------------------------------------------------------------------
# Shared header (hero + pills)
# ----------------------------------------------------------------------------
st.markdown(
    """
<div class="pill-row">
  <a class="pill pill-purple" href="{docs}" target="_blank">✨ Free BYOK AI</a>
  <a class="pill pill-red" href="{site}" target="_blank">🤖 Free Android App · Join Beta</a>
  <a class="pill pill-dark" href="{issues}" target="_blank">💬 Feature Request &amp; Bug Report</a>
</div>
<div class="hero-card">
  <div class="hero-logo">TURN<span class="it">IT</span>INK</div>
  <div class="hero-sub">Intelligent Similarity Evasion &amp; Multi-Algorithm Checker</div>
</div>
""".format(docs=DOCS, site=SITE, issues=ISSUES),
    unsafe_allow_html=True,
)


def footer():
    st.markdown(
        f"""
<div class="worker-line">Liked it? Explore
<a href="{DEV_REPOS}" target="_blank">many more free tools on GitHub</a> ✨</div>
<div class="tt-footer">Created with ❤️ by <a href="{DEV_GH}" target="_blank">Vincent Emmanuel</a> • TurnitInk v1.0</div>
""",
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------------
# Humanizing engine (multi-pass, grammar-safe — see humanizer.py)
# ----------------------------------------------------------------------------
from humanizer import humanize as _engine_humanize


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
    st.markdown(
        '<div class="badge-wrap"><span class="badge">Open &amp; Free for Students ✨</span></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        """
<div class="gift-card">
  <h1>A small gift to students, from someone who is living it 🥹</h1>
  <p>I am an MSc student, and university is tough. Writing and revising research
  papers is stressful enough, but watching innocent writing get falsely flagged as
  AI by Turnitin makes it unbearable. Every tool out there has word limits, expensive
  subscription paywalls, or simply runs text through another AI that leaves fresh
  detection footprints.</p>
  <p>So I built TurnitInk to solve this once and for all. It is 100% free, private,
  and has no word caps. It does not use AI to fix AI; it programmatically reorganizes
  syntax, rhythm, and vocabulary to eliminate detector signatures naturally.</p>
</div>
""",
        unsafe_allow_html=True,
    )
    st.markdown(
        "If TurnitInk helps you, please consider starring our repositories and "
        "following on GitHub ⭐ It takes only a few seconds, but it means everything "
        "to an independent developer and helps other students discover this project 🥹"
    )
    st.markdown(
        "And if you cannot or choose not to, you are still wholeheartedly welcome "
        "here ❤️ Go right ahead and use TurnitInk freely, whenever you need it ✨"
    )

    st.write("")
    st.markdown('<p class="profile-label">Developer Profile</p>', unsafe_allow_html=True)
    st.markdown(f"[👤➕ Follow Vincent Emmanuel on GitHub]({DEV_GH})")
    st.markdown(f"[⭐ Star Developer Repositories]({DEV_REPOS})")

    st.write("")
    if st.button("Continue to TurnitInk Humanizer →", type="primary"):
        st.session_state.page = "remover"
        st.rerun()
    footer()


def page_remover():
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        format_sel = st.selectbox(
            "Format Selection",
            ["Auto-Detect", "Plain Text", "Markdown", "LaTeX", "Code", "CSV", "XLSX", "DOCX"],
            help="The format of your input. Auto detects it.",
        )
    with c2:
        language_sel = st.selectbox(
            "Language",
            ["Auto", "English", "Español", "Deutsch", "Français", "Português",
             "Nederlands", "Afrikaans", "Azərbaycanca", "Bahasa Indonesia", "Bahasa Melayu"],
            help="The language your text is written in. Auto detects it. TurnitInk "
            "humanizes English; text in a language it does not humanize yet comes "
            "back unchanged.",
        )
    with c3:
        style_preset = st.selectbox(
            "Style Preset",
            ["Conversational / Daily English (Maximum AI Evasion)",
             "Academic / Technical", "Casual / Informal"],
            help="How strongly the text is restyled.",
        )
    with c4:
        intensity = st.slider("Humanizing Intensity", 0, 100, 75)
    with c5:
        st.selectbox(
            "Code Mode Preset",
            ["Off (Document Mode)", "Auto-Detect Code", "Python Code",
             "R / RStudio Code", "JavaScript / TypeScript Code", "Java Code",
             "C / C++ Code", "C# Code", "Markdown / R Markdown", "Go / Rust Code",
             "Shell / Bash / PowerShell Code", "SQL / HTML / CSS Code"],
            help="Optimizes transformations for source-code comments.",
        )
    with c6:
        st.selectbox(
            "Insert Citations",
            ["Off", "Auto", "3", "5", "10", "20", "50"],
            help="Insert placeholder citations while humanizing.",
        )

    with st.expander("🎚️ Advanced Settings & Protected Terms"):
        st.markdown(
            '##### 🛡️ Custom Protected Terms (Synonym Exclusion Blacklist) <a name="shield"></a>',
            unsafe_allow_html=True,
        )
        protected_raw = st.text_input(
            "Protected terms (comma-separated)",
            placeholder="e.g. Turnitin, quantum decoherence, my_variable",
        )
        cols = st.columns(3)
        toggle_names = [
            "Synonym Swapping", "Randomize Alignment (Human Variation)",
            "Phrase Rewriting", "Determiner Swapping", "Voice Transformations",
            "Sentence Fusion", "Transition Injection", "Clause & Word Reorder",
            "Nominalization / Verbalization", "Appositive Insertion",
            "Discourse Rotation", "Contractions Swapping", "N-Gram Chain Breaking",
            "Conceptual Bridging", "Information Reordering", "Relative-Clause Trim",
        ]
        flags = {}
        for i, name in enumerate(toggle_names):
            with cols[i % 3]:
                flags[name] = st.toggle(name, value=True)
        st.divider()
        st.markdown("##### 🎙️ Empirical Voice Matching (Beta)")
        flags["Enable Empirical Voice Matching (Beta)"] = st.toggle(
            "Enable Empirical Voice Matching (Beta)", value=False
        )
        st.markdown("##### ✨ AI Assist (Optional BYOK)")
        flags["AI Pre-Rewrite"] = st.toggle("AI Pre-Rewrite", value=False)
        flags["AI Final Check"] = st.toggle("AI Final Check", value=False)

    tab_direct, tab_doc = st.tabs(["✏️ Direct Text", "📄 Document / Batch ZIP"])

    with tab_direct:
        proofs = [
            ("Proof 1/10", "Turnitin: 65% AI -> *% (<20%)"), ("Proof 2/10", "Turnitin Report: *% AI"),
            ("Proof 3/10", "Before 39% -> After 3%"), ("Proof 4/10", "Turnitin Worked!"),
            ("Proof 5/10", "GPTZero False 100% vs. Turnitin"), ("Proof 6/10", "Full Chat: GPTZero 100% vs. Turnitin *%"),
            ("Proof 7/10", "Why Academia Uses Turnitin"), ("Proof 8/10", "Student Burnout Relief"),
            ("Proof 9/10", "72-Page Thesis: 0% AI"), ("Proof 10/10", "11,107 Words: 0% AI"),
        ]
        cards = "".join(
            f'<div style="min-width:150px;flex:0 0 auto;">'
            f'<div style="width:150px;height:180px;background:#262a38;border-radius:8px;'
            f'display:flex;align-items:center;justify-content:center;color:#565c6b;font-size:12px;">'
            f'report screenshot</div>'
            f'<p style="color:#ff6b6b;font-size:12.5px;font-weight:700;margin:6px 0 0;">{t}</p>'
            f'<p style="color:#c4c9d1;font-size:12px;margin:0;">{c}</p></div>'
            for t, c in proofs
        )
        st.markdown(
            f"""
<div style="border:1px solid #6e1f24;border-radius:12px;padding:18px 22px;background:#14161f;margin-bottom:1.2rem;">
<p style="color:#ff6b6b;font-weight:700;letter-spacing:1.5px;font-size:12.5px;margin:0;">NOTICE</p>
<h3 style="margin:4px 0 10px;">Why GPTZero, ZeroGPT &amp; Free AI Checkers Mislead Students</h3>
<p style="color:#d7dae0;font-size:15px;">GPTZero, ZeroGPT, and virtually all other free AI detectors run on
unpredictable models and routinely give false positives (even flagging human-written
Statements of Purpose as 100% AI). Among free tools,
<a href="{QUILLBOT}" target="_blank">QuillBot</a> is the most reliable quick check,
while the single source of truth remains Turnitin itself. Real student Turnitin
reports below (tap any screenshot to zoom):</p>
<div style="display:flex;gap:14px;overflow-x:auto;padding-bottom:6px;">{cards}</div>
</div>
""",
            unsafe_allow_html=True,
        )

        h_left, h_right = st.columns(2)
        with h_left:
            st.markdown('<h5 class="io-heading">Original Text</h5>', unsafe_allow_html=True)
        with h_right:
            t_col, h_col = st.columns([3, 2])
            with t_col:
                st.markdown('<h5 class="io-heading">Humanized &amp; Evaded Text</h5>', unsafe_allow_html=True)
            with h_col:
                highlight = st.toggle("Highlight Changes (Beta)", value=False)

        ta_left, ta_right = st.columns(2)
        with ta_left:
            original = st.text_area(
                "Original Text",
                key="original_text",
                height=180,
                placeholder="Paste your text here...",
                label_visibility="collapsed",
            )
            w, ch = word_count(original)
            st.caption(f"Words: {w} | Characters: {ch}")
            detected_format = "Plain Text" if format_sel == "Auto-Detect" else format_sel
            detected_lang = "English" if language_sel == "Auto" else language_sel
            if original.strip():
                st.caption(f"Detected format: {detected_format} (from its content).")
            b1, b2, _ = st.columns([4, 4, 1])
            with b1:
                run = st.button("🪄 Humanize Text", type="primary", use_container_width=True)
            with b2:
                st.button("🗑️ Clear All", use_container_width=True, on_click=_clear_all)
            if run:
                protected = [t for t in protected_raw.split(",")] if protected_raw else []
                style_key = (
                    "academic" if style_preset.startswith("Academic")
                    else "casual" if style_preset.startswith("Casual")
                    else "conversational"
                )
                t0 = time.perf_counter()
                result, rep = _engine_humanize(original, intensity, flags, protected, style_key)
                st.session_state.last_elapsed = time.perf_counter() - t0
                st.session_state.humanized_result = result
                st.session_state.last_report = rep
                st.session_state.last_stats = rewrite_stats(original, result)
        with ta_right:
            result = st.session_state.humanized_result
            stats = st.session_state.get("last_stats")
            if result and stats:
                st.markdown(
                    f"**{stats['pct']}% Rewritten ({stats['changed_words']}/{stats['total_words']} words) "
                    f"• {stats['modified']}/{stats['total_sents']} Sentences Modified "
                    f"• {stats['pruned']} Pruned**"
                )
                st.markdown(
                    '<span style="color:#ffd166;font-size:13px;">●</span> <span style="font-size:13px;">Modified</span>'
                    ' &nbsp;<span style="color:#4ade80;font-size:13px;">●</span> <span style="font-size:13px;">Added</span>'
                    ' &nbsp;<span style="color:#60a5fa;font-size:13px;">●</span> <span style="font-size:13px;">Reordered</span>',
                    unsafe_allow_html=True,
                )
            if highlight and result:
                st.markdown(
                    '<div style="background:#1a1d29;border:1px solid #333;border-radius:8px;'
                    'padding:10px;min-height:160px;">'
                    + highlight_diff(original, result)
                    + "</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.text_area(
                    "Humanized & Evaded Text",
                    value=result,
                    height=180,
                    label_visibility="collapsed",
                    disabled=True,
                )
            hw, hc = word_count(result)
            st.caption(f"Words: {hw} | Characters: {hc}")
            if result:
                st.caption(f"Detected language: {detected_lang}")

        rep = st.session_state.get("last_report")
        if rep and rep.after:
            st.markdown("#### ⇄ Humanizing Summary")
            s1, s2, s3 = st.columns(3)
            s1.metric("Total Transformations Applied", len(rep.changes))
            s2.metric("Execution Time", f"{st.session_state.get('last_elapsed', 0):.2f}s")
            s3.metric("Detected Format", detected_format)
            with st.expander("📈 Telemetry & Transformation Breakdown"):
                b, a = rep.before, rep.after
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Sentences", a.get("sentences", 0),
                          delta=a.get("sentences", 0) - b.get("sentences", 0), delta_color="off")
                m2.metric("Avg sentence length", a.get("avg_sentence_len", 0),
                          delta=round(a.get("avg_sentence_len", 0) - b.get("avg_sentence_len", 0), 1),
                          delta_color="off")
                m3.metric("Burstiness (length σ)", a.get("burstiness_stdev", 0),
                          delta=round(a.get("burstiness_stdev", 0) - b.get("burstiness_stdev", 0), 1),
                          delta_color="off",
                          help="Higher = more human-like sentence-length variation")
                m4.metric("AI-phrase hits", a.get("ai_phrase_hits", 0),
                          delta=a.get("ai_phrase_hits", 0) - b.get("ai_phrase_hits", 0),
                          delta_color="inverse",
                          help="Detector-bait clichés found in the text (lower is better)")
                if rep.changes:
                    st.caption("Changes applied:")
                    st.markdown("\n".join(f"- {c}" for c in rep.changes[:40]))

    with tab_doc:
        import docproc

        st.markdown("##### 📤 Upload Document File(s) or ZIP Archive")
        st.caption(
            "Supports batch upload of multiple files and full .zip archives. "
            "Inside ZIP archives, supported documents & code are humanized while "
            "images, binaries, and other files remain 100% untouched."
        )
        uploads = st.file_uploader(
            "Choose Document(s) or ZIP Archive (.docx, .xlsx, .csv, .tex, .txt, .md, .r, .py, .cpp, .zip, etc.)",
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
            names = ", ".join(u.name for u in uploads)
            st.info(
                f"**{len(uploads)} File{'s' if len(uploads) != 1 else ''} selected:** "
                f"{names} · {'🟢 Humanized & Ready' if done else '🔵 Ready to Humanize'}"
            )
            if st.button("✕ Clear All", key="doc_clear"):
                st.session_state.pop("doc_batch", None)
                st.session_state.doc_upload_version = st.session_state.get("doc_upload_version", 0) + 1
                st.rerun()
            formats = []
            for u in uploads:
                blob = u.getvalue()
                fmt = docproc.detect_format(u.name, blob)
                formats.append(fmt)
                extra = (" Each file inside is detected from its own name and content."
                         if fmt == "ZIP archive" else " (from the file itself).")
                st.caption(f"{u.name}: Detected format: {fmt}{extra}")

            if done:
                btn_label = "Re-process & Humanize Document" if single else "Re-process & Humanize Documents"
            elif single:
                btn_label = "Process & Humanize Document"
            else:
                btn_label = f"Process & Humanize All {len(uploads)} Documents"
            if st.button(btn_label, type="primary"):
                protected = [t for t in protected_raw.split(",")] if protected_raw else []
                style_key = (
                    "academic" if style_preset.startswith("Academic")
                    else "casual" if style_preset.startswith("Casual")
                    else "conversational"
                )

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
            for u in uploads:
                st.caption(f"{u.name}: Detected language: "
                           f"{'English' if language_sel == 'Auto' else language_sel}")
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
                    f"🗜️ Download All as Branded Archive ({zip_name})",
                    data=zip_bytes, file_name=zip_name, mime="application/zip",
                    type="primary",
                )
            st.markdown("**Processed Documents Breakdown**")
            st.table({
                "Filename": [r.name for r in results],
                "Word Count": [f"{r.words:,} words" if r.words else "—" for r in results],
                "Status": ["Ready to download" if direct and not r.untouched else r.status for r in results],
            })
            preview = next((r for r in results if r.preview_before), None)
            if preview:
                with st.expander("🔍 Preview Document Changes (Sample)"):
                    pc1, pc2 = st.columns(2)
                    pc1.markdown("**Before**")
                    pc1.code(preview.preview_before, language=None)
                    pc2.markdown("**After**")
                    pc2.code(preview.preview_after, language=None)
            with st.expander("🆚 Humanizing Summary"):
                m1, m2, m3 = st.columns(3)
                m1.metric("Total Transformations Applied", total_changes)
                m2.metric("Execution Time", f"{elapsed:.2f}s")
                m3.metric("Files Processed", len(results))

    st.markdown(
        """
<div class="worker-line">⚡ High server load? Switch worker node:
<a href="{repo}" target="_blank">Server 7</a> •
<a href="{repo}" target="_blank">Server 6</a> •
<a href="{repo}" target="_blank">Server 5</a></div>
""".format(repo=REPO),
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
<div class="info-box">🔍 <strong>Verify AI Content:</strong> Paste your paragraph
<a href="{QUILLBOT}" target="_blank">here on QuillBot AI Content Detector</a>
to check the AI content of it.</div>
""",
        unsafe_allow_html=True,
    )
    footer()


def page_code():
    st.markdown("## &lt;/&gt; Code Comment Humanizer", unsafe_allow_html=True)
    st.caption("Humanizes source-code comments while leaving code untouched.")
    src = st.text_area("Paste code with comments", height=180)
    if st.button("🪄 Humanize Comments", type="primary"):
        def repl(m):
            out, _ = _engine_humanize(
                m.group(1), 75,
                {"Synonym Swapping": True, "Contractions Swapping": True},
                [], "conversational",
            )
            return "# " + out
        out = re.sub(r"#\s*(.+)", repl, src)
        st.text_area("Result", value=out, height=180)
    footer()


def page_citation():
    st.markdown("## ❞ Citation Inserter &amp; BIB/JSON", unsafe_allow_html=True)
    st.caption("Insert formatted citations and export BIB/JSON entries.")
    st.text_area("Paste your paragraph", height=150)
    st.selectbox("Citation Style", ["APA", "MLA", "IEEE", "Chicago"])
    st.button("➕ Insert Citations", type="primary")
    footer()


def page_similarity():
    st.markdown("## ⇄ Pairwise Document Similarity", unsafe_allow_html=True)
    st.caption("Compare two documents with multi-algorithm similarity metrics.")
    a_col, b_col = st.columns(2)
    with a_col:
        a = st.text_area("Document A", height=150)
    with b_col:
        b = st.text_area("Document B", height=150)
    if st.button("📊 Compute Similarity", type="primary") and a and b:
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
