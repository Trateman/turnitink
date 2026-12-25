"""TurnitInk — quality-focused humanizing engine.

Independent re-implementation. Multi-pass, grammar-safe transformations:

1.  Normalize whitespace
2.  AI-phrase cleanup        (removes detector-bait clichés — always thorough)
3.  Contraction swap         (style-aware: academic expands, others contract)
4.  Curated synonym swap     (POS-aware, lemminflect-inflected, hand-safe pairs)
5.  Determiner variation     (number-safe: only before singular nouns)
6.  Sentence fusion / split  (burstiness; neutral connectors only)
7.  Transition injection     (additive transitions only — no false contrast)
8.  Opener variation         (rotates repeated sentence openings)
9.  Polish                   (a/an agreement, capitalization, spacing — always on)
10. Relative-clause trim     ("that was collected" -> "collected")
    + semicolon splitting & proper-noun guards in fusion/transition passes

Every pass is probability-scaled by intensity and skips protected terms.
Synonym substitutions come from a curated map rather than free WordNet
lookup, so replacements never drift sense ("artificial" ✗→ "unreal").
"""

from __future__ import annotations

import random
import re
import statistics
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# NLP stack
# ---------------------------------------------------------------------------
import nltk
from nltk import pos_tag, sent_tokenize
from nltk.tokenize import TreebankWordTokenizer
from lemminflect import getInflection, getLemma


# ---------------------------------------------------------------------------
# Lexicons
# ---------------------------------------------------------------------------

# Classic AI-detector bait → plainer alternatives (longest match wins).
AI_PHRASES = {
    "it is important to note that": "note that",
    "it's important to note that": "note that",
    "it is worth noting that": "keep in mind that",
    "it's worth noting that": "keep in mind that",
    "it goes without saying that": "clearly,",
    "it goes without saying": "clearly",
    "plays a crucial role in": "matters for",
    "plays a crucial role": "matters",
    "play a crucial role in": "matter for",
    "play a crucial role": "matter",
    "plays a pivotal role": "matters",
    "serves as a testament to": "shows",
    "a testament to": "a sign of",
    "due to the fact that": "because",
    "in the event that": "if",
    "in order to": "to",
    "at the end of the day": "ultimately",
    "when it comes to": "for",
    "in today's fast-paced world": "today",
    "in today's digital age": "today",
    "in today's world": "today",
    "in the modern world": "today",
    "delve into": "explore",
    "delves into": "explores",
    "delved into": "explored",
    "delving into": "exploring",
    "in conclusion": "overall",
    "first and foremost": "first",
    "last but not least": "finally",
    "it's no secret that": "clearly,",
    "needless to say": "clearly,",
    "a wide range of": "many",
    "a plethora of": "plenty of",
    "a myriad of": "many",
    "the fact that": "that",
    "as a result of": "because of",
    "in light of the fact that": "because",
    "has the ability to": "can",
    "have the ability to": "can",
    "is able to": "can",
    "are able to": "can",
    "takes into account": "considers",
    "take into account": "consider",
    "plays a significant role in": "matters for",
    "plays a significant role": "matters",
    "stands as a testament to": "shows",
    "in the realm of": "in",
    "the majority of": "most",
    "a significant number of": "many",
    "it should be noted that": "note that",
    "as such,": "so,",
}

# Single-word AI clichés → plainer synonyms (formal-cliché → natural).
AI_WORDS = {
    "utilize": "use", "utilizes": "uses", "utilized": "used", "utilizing": "using",
    "utilization": "use", "leverage": "use", "leverages": "uses", "leveraged": "used",
    "facilitate": "help", "facilitates": "helps", "facilitated": "helped",
    "demonstrates": "shows", "demonstrate": "show", "demonstrated": "showed",
    "numerous": "many", "plethora": "plenty", "myriad": "many",
    "crucial": "key", "pivotal": "key", "paramount": "top",
    "robust": "solid", "seamless": "smooth", "seamlessly": "smoothly",
    "comprehensive": "full", "intricate": "complex", "meticulous": "careful",
    "meticulously": "carefully", "cutting-edge": "new", "state-of-the-art": "latest",
    "elevate": "raise", "elevates": "raises", "streamline": "simplify",
    "streamlines": "simplifies", "underscore": "stress", "underscores": "shows",
    "boasts": "has", "boast": "have", "endeavor": "try", "endeavors": "tries",
    "commence": "start", "commences": "starts",
    "furthermore": "also", "moreover": "plus", "additionally": "also",
    "nevertheless": "still", "nonetheless": "still",
    "subsequently": "later", "approximately": "about", "sufficient": "enough",
    "obtain": "get", "obtains": "gets", "purchase": "buy", "purchases": "buys",
    "assist": "help", "assists": "helps", "assistance": "help",
    "require": "need", "requires": "needs",
    "regarding": "about", "concerning": "about",
    "landscape": "field", "realm": "area",
    "foster": "build", "fosters": "builds", "garner": "earn", "garnered": "earned",
    "enhance": "improve", "enhances": "improves", "enhanced": "improved",
    "intricacies": "details", "landscapes": "fields", "tapestry": "mix",
    "beacon": "sign", "groundbreaking": "new", "revolutionize": "transform",
    "revolutionizes": "transforms", "transformative": "sweeping",
    "innovative": "new", "vibrant": "lively", "vast": "huge",
    "pivotal role": "key role", "whilst": "while", "amongst": "among",
    "in addition": "also", "consequently": "so", "thus": "so",
    "acquire": "get", "acquires": "gets", "reside": "live", "resides": "lives",
    "witness": "see", "witnessed": "saw", "showcase": "show", "showcases": "shows",
}

CONNECTIVES = {
    "however", "moreover", "furthermore", "additionally", "therefore", "thus",
    "consequently", "meanwhile", "notably", "interestingly", "overall", "also",
    "plus", "so", "still", "yet", "besides", "instead", "rather", "likewise",
    "similarly", "hence", "accordingly", "subsequently", "in addition",
    "by contrast", "in practice", "on the other hand", "that said", "even so",
}

CONTRACTIONS_EXPAND = {
    "don't": "do not", "doesn't": "does not", "didn't": "did not",
    "can't": "cannot", "won't": "will not", "isn't": "is not", "aren't": "are not",
    "it's": "it is", "i'm": "i am", "we're": "we are", "they're": "they are",
    "you're": "you are", "i've": "i have", "we've": "we have",
    "that's": "that is", "there's": "there is", "couldn't": "could not",
    "shouldn't": "should not", "wouldn't": "would not", "hasn't": "has not",
    "haven't": "have not", "wasn't": "was not", "weren't": "were not",
    "let's": "let us", "who's": "who is", "what's": "what is",
}
CONTRACTIONS_CONTRACT = {v: k for k, v in CONTRACTIONS_EXPAND.items()}
CONTRACTIONS_CONTRACT.update({
    "do not": "don't", "does not": "doesn't", "did not": "didn't",
    "is not": "isn't", "are not": "aren't", "will not": "won't",
    "it is": "it's", "we are": "we're", "they are": "they're",
    "you are": "you're", "i am": "i'm", "we have": "we've", "i have": "i've",
    "that is": "that's", "there is": "there's", "could not": "couldn't",
    "should not": "shouldn't", "would not": "wouldn't", "has not": "hasn't",
    "have not": "haven't", "was not": "wasn't", "were not": "weren't",
})

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "else", "when", "at",
    "by", "for", "with", "about", "against", "between", "into", "through",
    "during", "before", "after", "above", "below", "to", "from", "up", "down",
    "in", "out", "on", "off", "over", "under", "again", "further", "once",
    "here", "there", "all", "any", "both", "each", "few", "more", "most",
    "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so",
    "than", "too", "very", "can", "will", "just", "should", "now", "of",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "i", "you", "he", "she", "it", "we", "they", "them",
    "his", "her", "its", "our", "their", "my", "your", "this", "that",
    "these", "those", "as", "which", "who", "whom", "what",
}

AN_EXCEPTIONS = {"hour", "honest", "honor", "heir", "hourly", "honorable"}
A_EXCEPTIONS = {"university", "user", "unique", "one", "once", "european", "uniform", "useful", "unicorn", "union", "unit", "united"}

def _starts_proper(sent: str) -> bool:
    """True if the sentence opens with a proper noun (never lowercase those)."""
    first = sent.lstrip("\"'([“‘ ").split()[:1]
    if not first:
        return False
    word = first[0].strip(",;")
    if word == "I" or any(c.isupper() for c in word[1:]) or word.startswith(("I'", "I’")):
        return True
    try:
        return pos_tag([word])[0][1] in ("NNP", "NNPS")
    except Exception:
        return False


# Fusion uses neutral connectors only — contrast/causality must not be invented.
FUSION_CONNECTORS = [", and ", "; ", " and "]

# Additive transitions only (never contrastive like "however"/"that said").
CASUAL_TRANSITIONS = ["Plus,", "Also,"]
ACADEMIC_TRANSITIONS = ["Notably,", "Interestingly,"]

# ---------------------------------------------------------------------------
# Curated synonym map: (lemma, UPOS) -> replacement lemma.
# Every pair hand-checked to be sense-safe in the vast majority of contexts.
# ACADEMIC_ONLY / CASUAL_ONLY gate register-specific pairs.
# ---------------------------------------------------------------------------
CURATED: dict[tuple[str, str], str] = {
    # verbs
    ("show", "VERB"): "reveal",
    ("find", "VERB"): "discover",
    ("get", "VERB"): "receive",
    ("make", "VERB"): "create",
    ("keep", "VERB"): "hold",
    ("give", "VERB"): "offer",
    ("let", "VERB"): "allow",
    ("say", "VERB"): "mention",
    ("think", "VERB"): "believe",
    ("seem", "VERB"): "appear",
    ("start", "VERB"): "begin",
    ("begin", "VERB"): "start",
    ("change", "VERB"): "shift",
    ("move", "VERB"): "shift",
    ("reduce", "VERB"): "lower",
    ("cut", "VERB"): "lower",
    ("increase", "VERB"): "raise",
    ("support", "VERB"): "back",
    ("include", "VERB"): "cover",
    ("allow", "VERB"): "let",
    ("affect", "VERB"): "influence",
    ("create", "VERB"): "produce",
    ("provide", "VERB"): "offer",
    ("build", "VERB"): "create",
    ("lead", "VERB"): "guide",
    ("handle", "VERB"): "manage",
    ("gain", "VERB"): "earn",
    ("earn", "VERB"): "gain",
    ("achieve", "VERB"): "reach",
    ("highlight", "VERB"): "stress",
    ("claim", "VERB"): "argue",
    ("state", "VERB"): "say",
    ("discuss", "VERB"): "cover",
    ("address", "VERB"): "tackle",
    ("remain", "VERB"): "stay",
    ("focus", "VERB"): "center",
    ("explore", "VERB"): "examine",
    ("fall", "VERB"): "drop",
    ("drop", "VERB"): "fall",
    ("use", "VERB"): "employ",
    ("face", "VERB"): "meet",
    ("pose", "VERB"): "present",
    ("shape", "VERB"): "mold",
    ("drive", "VERB"): "fuel",
    ("hold", "VERB"): "keep",
    # nouns
    ("student", "NOUN"): "learner",
    ("method", "NOUN"): "approach",
    ("issue", "NOUN"): "problem",
    ("benefit", "NOUN"): "advantage",
    ("advantage", "NOUN"): "benefit",
    ("disadvantage", "NOUN"): "drawback",
    ("drawback", "NOUN"): "downside",
    ("information", "NOUN"): "details",
    ("change", "NOUN"): "shift",
    ("role", "NOUN"): "part",
    ("challenge", "NOUN"): "obstacle",
    ("opportunity", "NOUN"): "prospect",
    ("impact", "NOUN"): "effect",
    ("finding", "NOUN"): "result",
    ("individual", "NOUN"): "person",
    ("individuals", "NOUN"): "people",
    # adjectives
    ("important", "ADJ"): "key",
    ("small", "ADJ"): "little",
    ("fast", "ADJ"): "quick",
    ("easy", "ADJ"): "simple",
    ("rare", "ADJ"): "uncommon",
    ("real", "ADJ"): "genuine",
    ("modern", "ADJ"): "current",
    ("useful", "ADJ"): "handy",
    ("solid", "ADJ"): "reliable",
    # adverbs
    ("slowly", "ADV"): "gradually",
    ("simply", "ADV"): "just",
    ("clearly", "ADV"): "obviously",
    ("obviously", "ADV"): "clearly",
    ("currently", "ADV"): "now",
    ("generally", "ADV"): "mostly",
    ("typically", "ADV"): "usually",
    ("increasingly", "ADV"): "more and more",
}
ACADEMIC_ONLY: dict[tuple[str, str], str] = {
    ("try", "VERB"): "attempt",
    ("buy", "VERB"): "purchase",
    ("put", "VERB"): "place",
    ("grow", "VERB"): "expand",
    ("solve", "VERB"): "resolve",
    ("stay", "VERB"): "remain",
    ("choose", "VERB"): "select",
    ("offer", "VERB"): "provide",
    ("way", "NOUN"): "approach",
    ("result", "NOUN"): "finding",
    ("results", "NOUN"): "findings",
    ("people", "NOUN"): "individuals",
    ("learner", "NOUN"): "student",
    ("main", "ADJ"): "primary",
    ("big", "ADJ"): "large",
    ("hard", "ADJ"): "difficult",
    ("common", "ADJ"): "widespread",
    ("different", "ADJ"): "distinct",
    ("true", "ADJ"): "accurate",
    ("sure", "ADJ"): "certain",
    ("necessary", "ADJ"): "essential",
    ("available", "ADJ"): "accessible",
    ("very", "ADV"): "highly",
    ("really", "ADV"): "truly",
    ("often", "ADV"): "frequently",
    ("sometimes", "ADV"): "occasionally",
    ("quickly", "ADV"): "rapidly",
    ("now", "ADV"): "currently",
}
CASUAL_ONLY: dict[tuple[str, str], str] = {
    ("difficult", "ADJ"): "tough",
    ("big", "ADJ"): "huge",
    ("very", "ADV"): "really",
    ("certainly", "ADV"): "definitely",
    ("thing", "NOUN"): "stuff",
    ("definitely", "ADV"): "certainly",
}


@dataclass
class Report:
    changes: list[str] = field(default_factory=list)
    before: dict = field(default_factory=dict)
    after: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _preserve_case(original: str, replacement: str) -> str:
    if original.isupper():
        return replacement.upper()
    if original[:1].isupper():
        return replacement.capitalize()
    return replacement


def _fix_article(article: str, next_word: str) -> str:
    w = next_word.lower().strip("\"'(")
    if not w:
        return article
    if w in AN_EXCEPTIONS:
        correct = "an"
    elif w in A_EXCEPTIONS:
        correct = "a"
    else:
        correct = "an" if w[0] in "aeiou" else "a"
    return _preserve_case(article, correct)


def _polish(text: str) -> str:
    text = re.sub(
        r"\b(a|an)\s+([A-Za-z][\w'-]*)",
        lambda m: _fix_article(m.group(1), m.group(2)) + " " + m.group(2),
        text,
    )
    text = _REPEATED_ARTICLE.sub(r"\1", text)
    text = re.sub(
        r",\s+(and|but|so)\s+(also|plus|however|moreover|furthermore|still|notably),",
        r", \1", text, flags=re.IGNORECASE,
    )
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r",\s*,", ",", text)
    text = re.sub(r",\s*\.", ".", text)
    text = re.sub(r"\.,", ".", text)
    text = re.sub(r",\.", ",", text)
    text = re.sub(r"([.!?]){2,}", r"\1", text)

    def _cap(m):
        return m.group(1) + m.group(2).upper()

    text = re.sub(r"(^|[.!?]\s+)([a-z])", _cap, text)
    text = re.sub(r"^\s*[,;]\s*", "", text)
    text = text.strip()
    if text and text[-1] not in ".!?\"')”’":
        text += "."
    return text


def _sentences(text: str) -> list[str]:
    try:
        return sent_tokenize(text)
    except Exception:
        return [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


# Abbreviations whose periods must not split sentences.
_ABBREVS = ["et al", "e.g", "i.e", "a.m", "p.m", "A.M", "P.M", "vs", "Dr", "Mr", "Mrs", "Ms", "Prof",
            "Fig", "Eq", "cf", "approx", "St", "Jr", "Sr", "Inc", "Ltd",
            "No", "Vol", "pp", "ed"]
_ONEDOT = "․"  # U+2024 one dot leader


def _mask_abbrevs(text: str) -> str:
    for ab in _ABBREVS:
        text = re.sub(rf"\b{re.escape(ab)}\.", ab + _ONEDOT, text)
    return text


def _unmask_abbrevs(text: str) -> str:
    return text.replace(_ONEDOT, ".")


def signals(text: str) -> dict:
    """Detector-style surface signals: uniformity + cliché density."""
    sents = _sentences(_mask_abbrevs(text))
    lengths = [len(s.split()) for s in sents] or [0]
    lower = text.lower()
    hits = [p for p in list(AI_PHRASES) + list(AI_WORDS) if re.search(rf"\b{re.escape(p)}\b", lower)]
    return {
        "sentences": len(sents),
        "words": len(text.split()),
        "avg_sentence_len": round(statistics.mean(lengths), 1),
        "burstiness_stdev": round(statistics.pstdev(lengths), 1) if len(lengths) > 1 else 0.0,
        "ai_phrase_hits": len(hits),
        "ai_phrases": hits[:8],
    }


# ---------------------------------------------------------------------------
# Passes
# ---------------------------------------------------------------------------

def _wording_pattern(table):
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(table, key=len, reverse=True))) + r")(?!\w)", re.I)


def _replace_wording(text, table, pattern, rng, probability, changes, locked):
    def replace(match):
        original = match[0]
        replacement = _preserve_case(original, table.get(original.lower(), original))
        if replacement == original:
            return original
        if locked and len(original.split()) != len(replacement.split()):
            return original
        if rng.random() >= probability:
            return original
        changes.append(f"wording: '{original}' -> '{replacement}'")
        return replacement
    return pattern.sub(replace, text)


def _contractions(text: str, style: str, rng: random.Random, p: float, changes: list) -> str:
    table = CONTRACTIONS_EXPAND if style == "academic" else CONTRACTIONS_CONTRACT
    for src, dst in table.items():
        pat = re.compile(rf"\b{re.escape(src)}\b", re.IGNORECASE)
        if pat.search(text) and rng.random() < p:
            text = pat.sub(lambda m: _preserve_case(m.group(0), dst), text)
            changes.append(f"contraction: '{src}' -> '{dst}'")
    return text


_PENN_TO_UPOS = {
    "NN": "NOUN", "NNS": "NOUN", "NNP": "NOUN", "NNPS": "NOUN",
    "VB": "VERB", "VBD": "VERB", "VBG": "VERB", "VBN": "VERB", "VBP": "VERB", "VBZ": "VERB",
    "JJ": "ADJ", "JJR": "ADJ", "JJS": "ADJ",
    "RB": "ADV", "RBR": "ADV", "RBS": "ADV",
}


_SPAN_TOKENIZER = TreebankWordTokenizer()


def _tagged_spans(text):
    spans = list(_SPAN_TOKENIZER.span_tokenize(text))
    return list(zip(pos_tag([text[start:end] for start, end in spans]), spans))


def _synonyms(text: str, style: str, rng: random.Random, p: float,
              protected: set[str], changes: list) -> str:
    try:
        tagged = _tagged_spans(text)
    except Exception:
        return text
    table = dict(CURATED)
    if style == "academic":
        table.update(ACADEMIC_ONLY)
    else:
        table.update(CASUAL_ONLY)
    out = []
    cursor = 0
    swapped = 0
    cap = max(1, round(len(tagged) * (0.05 + 0.25 * p)))
    for (tok, penn), (start, end) in tagged:
        lower = tok.lower()
        upos = _PENN_TO_UPOS.get(penn)
        if (
            tok.isalpha() and upos and penn not in {"NNP", "NNPS"} and len(lower) >= 3
            and lower not in STOPWORDS and lower not in protected
            and lower not in AI_WORDS and swapped < cap
            and not any(c.isupper() for c in tok[1:])
            and rng.random() < p
        ):
            lemma = (getLemma(lower, upos) or (lower,))[0]
            repl_base = table.get((lemma, upos)) or table.get((lower, upos))
            if repl_base:
                inflected = (getInflection(repl_base, tag=penn) or (tok,))[0]
                if inflected.lower() != lower and inflected.isalpha():
                    replacement = _preserve_case(tok, inflected)
                    out.extend((text[cursor:start], replacement))
                    cursor = end
                    swapped += 1
                    changes.append(f"synonym: '{tok}' -> '{replacement}'")
    out.append(text[cursor:])
    return "".join(out)


def _determiners(text: str, rng: random.Random, p: float, changes: list) -> str:
    """the -> this, only before singular nouns (number-safe)."""
    try:
        tagged = _tagged_spans(text)
    except Exception:
        return text
    out = []
    cursor = 0
    for i, ((tok, _), (start, end)) in enumerate(tagged):
        if (
            tok.lower() == "the" and i + 1 < len(tagged)
            and tagged[i + 1][0][1] == "NN"
            and tagged[i + 1][0][0].islower()
            and rng.random() < p * 0.15
        ):
            out.extend((text[cursor:start], _preserve_case(tok, "this")))
            cursor = end
            changes.append("determiner: 'the' -> 'this'")
    out.append(text[cursor:])
    return "".join(out)


_REL_REL = re.compile(
    r"\b(?:that|which|who)\s+(?:was|were|is|are|has been|have been|had been)\s+([a-z]+(?:ed|en))\b",
    re.IGNORECASE,
)


def _trim_relatives(text: str, rng: random.Random, p: float, changes: list) -> str:
    """'the data that was collected' -> 'the data collected' (cuts AI wordiness)."""
    def _sub(m: re.Match) -> str:
        if rng.random() >= p:
            return m.group(0)
        changes.append(f"relative trim: '{m.group(0)}' -> '{m.group(1)}'")
        return m.group(1)
    return _REL_REL.sub(_sub, text)


def _strip_dashes(text: str, rng: random.Random, p: float, changes: list) -> str:
    """Replace em/en-dashes — a well-known AI tell — with comma constructions,
    matching the reference tool's behavior ("works — but" -> "works, and yet,")."""
    original = text
    # parenthetical dash pair: " — x — " -> ", x, "
    text = re.sub(r"\s*[—–]\s*([^—–,;]+?)\s*[—–]\s*", lambda m: ", " + m.group(1).strip() + ", ", text)
    # " — but/yet/however " -> ", and yet, "
    text = re.sub(r"\s*[—–]\s*(?:but|yet|however)\s+", ", and yet, ", text)
    # sentence-final dash clause: ". — x" -> ". X" is rare; remaining " — " -> ", "
    text = re.sub(r"\s*[—–]\s*", ", ", text)
    # double hyphen
    text = re.sub(r"\s*--\s*", ", ", text)
    if text != original:
        changes.append("punctuation: replaced em-dash(es) with comma constructions")
    return text


def _inject_end_marker(sent: str, style: str, rng: random.Random, p: float, changes: list) -> str:
    """Occasional sentence-final discourse marker: '..., on the whole.'"""
    if rng.random() >= p * 0.25:
        return sent
    words = sent.split()
    if len(words) < 8 or not sent.endswith((".", "!", "?")):
        return sent
    pool = {
        "academic": ["overall", "in broad terms"],
        "conversational": ["on the whole", "in the end"],
        "casual": ["really", "on the whole"],
    }[style]
    marker = rng.choice(pool)
    body = sent[:-1].rstrip().rstrip(",")
    changes.append(f"discourse marker: +', {marker}.'")
    return f"{body}, {marker}{sent[-1]}"


def _fuse_split(sents: list[str], fuse: bool, split: bool, rng: random.Random,
                p: float, changes: list, split_at=32) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(sents):
        s = sents[i]
        if (
            fuse and i + 1 < len(sents)
            and len(s.split()) < 11 and len(sents[i + 1].split()) < 11
            and s.endswith(".") and sents[i + 1].endswith(".")
            and re.match(r"^(?:The|This|These|They|We|It|You|He|She|That|Those)\s", sents[i + 1])
            and not _starts_proper(sents[i + 1])
            and rng.random() < p * 0.5
        ):
            first = s.rstrip(".!?")
            second = sents[i + 1]
            conn = rng.choice(FUSION_CONNECTORS)
            out.append(first + conn + second[0].lower() + second[1:])
            changes.append("fusion: merged two short sentences")
            i += 2
            continue
        # semicolon split: "a; b" -> "a. B" is another burstiness win
        if split and ";" in s and len(s.split()) >= split_at and rng.random() < p:
            head, tail = s.split(";", 1)
            if len(head.split()) >= 4 and len(tail.split()) >= 4:
                out.append(head.strip() + ".")
                tail = tail.strip()
                out.append(tail[0].upper() + tail[1:])
                changes.append("split: semicolon clause -> new sentence")
                i += 1
                continue
        if split and len(s.split()) >= split_at and rng.random() < p:
            m = re.search(r",\s+(and|but|so)\s+(?=(?:it|we|they|he|she|you|the|this|these|those)\s)", s)
            if m and m.start() > 30:
                a = s[: m.start()].strip() + "."
                b = s[m.end():].strip()
                if m.group(1) != "and":
                    b = m.group(1).capitalize() + " " + b
                out.extend([a, b[0].upper() + b[1:]])
                changes.append("split: broke up a long sentence")
                i += 1
                continue
        out.append(s)
        i += 1
    return out


def _inject_transition(sent: str, style: str, rng: random.Random, p: float, changes: list) -> str:
    words = sent.split()
    if len(words) < 9 or rng.random() >= p * 0.30:
        return sent
    first = words[0].lower().strip(",")
    if first in CONNECTIVES or " ".join(words[:2]).lower().rstrip(",") in CONNECTIVES:
        return sent
    if words[0].endswith(",") or words[1].endswith(","):  # already opens with an adverbial
        return sent
    if sent.lstrip().startswith(("\"", "'", "(", "•", "-")):
        return sent
    if _starts_proper(sent):
        return sent
    t = rng.choice(ACADEMIC_TRANSITIONS if style == "academic" else CASUAL_TRANSITIONS)
    changes.append(f"transition: +'{t}'")
    return f"{t} {sent[0].lower() + sent[1:]}"


_INTRO = re.compile(
    r"((?:To|In order to|If|When|Because|After|Before) [^,;:!?]{3,90}), "
    r"((?:the|a|an|we|they|you|it|this|these|he|she) [^,;:!?]+)\."
)
_PASSIVE = re.compile(
    r"((?:The|A|An) [a-z]+(?: [a-z]+){0,3}) (?:was|were) "
    r"(reviewed|approved|tested|measured|collected|created|published|completed|"
    r"recorded|designed|developed|analyzed|analysed|conducted|prepared|introduced|"
    r"evaluated|examined|revised|edited|verified|confirmed|observed|identified|"
    r"implemented|documented|selected|checked|discussed|considered|assessed|"
    r"produced|submitted|delivered|removed) "
    r"by (the [a-z]+(?: [a-z]+){0,2}|us|them|him|her|me)\."
)


def _restructure(sentence, flags, rng, p, changes):
    """Only move complete, simple clauses; keep tense and agent explicit."""
    passive = _PASSIVE.fullmatch(sentence)
    if passive and not flags.get("Keep word count") and flags.get("Active voice", True) and rng.random() < p:
        obj, verb, agent = passive.groups()
        subject = {"us": "We", "them": "They", "him": "He", "her": "She", "me": "I"}.get(agent, agent.capitalize())
        changes.append("voice: moved the named agent before the verb")
        return f"{subject} {verb} {obj.lower()}."
    intro = _INTRO.fullmatch(sentence)
    if intro and flags.get("Clause & Word Reorder", True) and rng.random() < p:
        head, main = intro.groups()
        if not re.search(r"\b(?:not|never|only|and|or|but|then)\b|n['’]t\b", main):
            changes.append("structure: moved introductory clause to the end")
            return main[0].upper() + main[1:] + " " + head[0].lower() + head[1:] + "."
    return sentence


# ---------------------------------------------------------------------------
# Main entry
# ---------------------------------------------------------------------------

def humanize(
    text: str,
    intensity: float,
    flags: dict,
    protected: list[str] | None = None,
    style: str = "conversational",
) -> tuple[str, Report]:
    """Return (humanized_text, report). Style: conversational | academic | casual."""
    rep = Report(before=signals(text))
    if intensity <= 0 or not text.strip():
        rep.after = rep.before.copy()
        return text, rep
    rng = random.Random(flags.get("Seed"))
    p = min(1.0, intensity / 100.0)
    protected_set = {t.strip().lower() for t in (protected or []) if t.strip()}
    anchors = _manuscript_anchor_pattern(protected)
    parts = []
    for line in text.splitlines(keepends=True):
        body = line.strip()
        if not body:
            parts.append(line)
            continue
        edits = []
        revised = _rewrite_line(body, flags, style, rng, p, protected_set, edits)
        if anchors.findall(body) != anchors.findall(revised):
            if flags.get("Wording", 100) and any(flags.get(name, True) for name in (
                "Direct verbs", "Tighten wording", "Phrase Rewriting", "Synonym Swapping",
            )):
                revised, checked = copyedit_manuscript(body, protected)
                edits = checked.changes
            else:
                revised = body
        if not revised or (flags.get("Keep word count") and len(body.split()) != len(revised.split())):
            revised = body
        if revised != body:
            rep.changes.extend(edits)
        parts.append(line.replace(body, revised, 1))
    result = "".join(parts)
    rep.after = signals(result)
    return result, rep


def _rewrite_line(text, flags, style, rng, p, protected_set, changes):
    def strength(key):
        return p * max(0, min(100, flags.get(key, 100))) / 100

    wording = strength("Wording")
    syntax = strength("Structure")
    tone = strength("Tone")
    locked = flags.get("Keep word count", False)
    work = text
    if wording and flags.get("Direct verbs", True):
        work = _replace_wording(work, _VERBS, _VERB_PATTERN, rng, wording, changes, locked)
    if wording and flags.get("Tighten wording", True):
        work = _replace_wording(work, _WORDY, _WORDY_PATTERN, rng, min(1, wording / .75), changes, locked)
    if wording and flags.get("Phrase Rewriting", True):
        work = _replace_wording(work, _PLAIN, _PLAIN_PATTERN, rng, min(1, wording / .75), changes, locked)
    if wording and flags.get("Synonym Swapping", True):
        alignment = max(0.0, min(100.0, flags.get("Synonym alignment", 100))) / 100
        if alignment:
            # Avoid immediately undoing a simplification such as "utilize" -> "use".
            excluded = protected_set | _PLAIN_TARGETS if changes else protected_set
            work = _synonyms(work, style, rng, wording * alignment, excluded, changes)
    if tone and not locked and flags.get("Contractions Swapping", True):
        work = _contractions(work, style, rng, tone, changes)
    if tone and flags.get("Determiner Swapping", True):
        work = _determiners(work, rng, tone, changes)
    if tone and flags.get("N-Gram Chain Breaking", True) and rng.random() < tone:
        work = _strip_dashes(work, rng, tone, changes)
    if syntax and not locked and flags.get("Relative-Clause Trim", True):
        work = _trim_relatives(work, rng, syntax, changes)

    sents = [_restructure(s, flags, rng, syntax, changes) for s in _sentences(_mask_abbrevs(work))]
    sents = _fuse_split(
        sents,
        fuse=not locked and flags.get("Sentence Fusion", True),
        split=flags.get("Split sentences", flags.get("Clause & Word Reorder", True)),
        rng=rng, p=syntax, changes=changes, split_at=flags.get("Split at", 26),
    )
    if not locked and flags.get("Transition Injection", False):
        sents = [_inject_transition(s, style, rng, tone, changes) for s in sents]
    if not locked and flags.get("Discourse Rotation", False):
        sents = [_inject_end_marker(s, style, rng, tone, changes) for s in sents]
    if not changes:
        return text
    return _unmask_abbrevs(_polish(" ".join(sents)))


# These edits target wording and obvious repetition without swapping technical
# terms, changing register, or adding new connections between claims.
_MANUSCRIPT_EDITS = {
    "at the present time": "currently",
    "at this point in time": "now",
    "by means of": "using",
    "despite the fact that": "although",
    "due to the fact that": "because",
    "for the purpose of": "for",
    "in close proximity to": "near",
    "in spite of the fact that": "although",
    "in the event that": "if",
    "in the vicinity of": "near",
    "in view of the fact that": "because",
    "is in agreement with": "agrees with",
    "are in agreement with": "agree with",
    "make an assessment of": "assess",
    "make use of": "use",
    "on a daily basis": "daily",
    "on a weekly basis": "weekly",
    "prior to": "before",
    "subsequent to": "after",
    "take into consideration": "consider",
    "takes into consideration": "considers",
    "utilize": "use",
    "utilized": "used",
    "utilizes": "uses",
    "utilizing": "using",
    "with regard to": "regarding",
    "with respect to": "regarding",
}
_PLAIN = {**AI_WORDS, **AI_PHRASES}
_PLAIN_PATTERN = _wording_pattern(_PLAIN)
# Wordy phrases that are not already covered by the plainer AI cliché table.
_WORDY = {key: value for key, value in _MANUSCRIPT_EDITS.items() if key not in _PLAIN}
_WORDY_PATTERN = _wording_pattern(_WORDY)
_VERBS = {
    "conduct an analysis of": "analyze", "conducted an analysis of": "analyzed",
    "perform an evaluation of": "evaluate", "performed an evaluation of": "evaluated",
    "conduct a review of": "review", "conducted a review of": "reviewed",
    "perform a review of": "review", "performed a review of": "reviewed",
    "conduct an assessment of": "assess", "conducted an assessment of": "assessed",
    "make a decision": "decide", "made a decision": "decided",
    "make a decision about": "decide on", "made a decision about": "decided on",
    "reach a conclusion": "conclude", "reached a conclusion": "concluded",
    "reach a conclusion about": "decide on", "reached a conclusion about": "decided on",
    "provide an explanation of": "explain", "provided an explanation of": "explained",
    "give an overview of": "outline", "gave an overview of": "outlined",
    "carry out an investigation of": "investigate", "carried out an investigation of": "investigated",
    "make a comparison between": "compare", "made a comparison between": "compared",
    "provide a description of": "describe", "provided a description of": "described",
    "give consideration to": "consider", "gave consideration to": "considered",
    "provide support for": "support", "provided support for": "supported",
}
_VERB_PATTERN = _wording_pattern(_VERBS)
_PLAIN_TARGETS = frozenset((*_PLAIN.values(), *_WORDY.values(), *_VERBS.values()))
_MANUSCRIPT_WORDING = re.compile(
    r"\b(?:" + "|".join(map(re.escape, _MANUSCRIPT_EDITS)) + r")\b", re.IGNORECASE,
)
_REPEATED_ARTICLE = re.compile(r"\b(a|an|the)[ \t]+\1\b", re.IGNORECASE)
_MANUSCRIPT_ANCHORS = (
    r'https?://[^\s<>]+|[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b10\.\d{4,9}/\S+|'
    r'“[^”\r\n]*”|‘[^’\r\n]*’|"[^"\r\n]*"|(?<!\w)\'[^\'\r\n]+\'(?!\w)|'
    r'\[[^\]\r\n]*\d[^\]\r\n]*\]|\([^()\r\n]*\d[^()\r\n]*\)|'
    r'(?<!\w)[+−±-]?\d+(?:[.,]\d+)*'
    r'(?:[ \t]*(?:[‐‑–—−±-]|to)[ \t]*\d+(?:[.,]\d+)*)?(?:[ \t]?[%‰])?'
)
_CLAIM_QUALIFIERS = re.compile(
    r"\b(?:no|not|never|neither|nor|without|cannot|may|might|can|could|should|"
    r"must|possibly|likely|unlikely|approximately|estimated|reported|"
    r"only|all|none|some|most|few|fewer|at least|at most|significant(?:ly)?)\b|n[’']t\b",
    re.IGNORECASE,
)


def _manuscript_anchor_pattern(protected):
    terms = sorted({term.strip() for term in (protected or []) if term.strip()}, key=len, reverse=True)
    pattern = _MANUSCRIPT_ANCHORS
    if terms:
        pattern = r"(?<!\w)(?:" + "|".join(map(re.escape, terms)) + r")(?!\w)|" + pattern
    return re.compile(pattern, re.IGNORECASE)


def copyedit_manuscript(
    text: str, protected: list[str] | None = None, *, rewrite: bool = True,
) -> tuple[str, Report]:
    """Propose targeted edits, then review each sentence for changed evidence."""
    anchors = _manuscript_anchor_pattern(protected)
    spans = [match.span() for match in anchors.finditer(text)]
    report = Report()
    result = []
    cursor = 0
    first_span = 0

    for masked in _sentences(_mask_abbrevs(text)):
        sentence = _unmask_abbrevs(masked)
        start = text.find(sentence, cursor)
        if start < 0:
            continue
        end = start + len(sentence)
        result.append(text[cursor:start])
        parts = []
        proposed = []
        last = 0
        while first_span < len(spans) and spans[first_span][1] <= start:
            first_span += 1
        for index in range(first_span, len(spans)):
            left, right = spans[index]
            if left >= end:
                break
            local_start = max(0, left - start)
            local_end = min(len(sentence), right - start)
            parts.append(_copyedit_prose(sentence[last:local_start], proposed, rewrite))
            parts.append(sentence[local_start:local_end])
            last = local_end
        parts.append(_copyedit_prose(sentence[last:], proposed, rewrite))
        candidate = "".join(parts)

        if (anchors.findall(sentence) == anchors.findall(candidate)
                and _CLAIM_QUALIFIERS.findall(sentence.lower()) == _CLAIM_QUALIFIERS.findall(candidate.lower())):
            result.append(candidate)
            report.changes.extend(proposed)
        else:
            result.append(sentence)
        cursor = end

    result.append(text[cursor:])
    return "".join(result), report


def _copyedit_prose(text, changes, rewrite):
    def replace(match):
        original = match.group()
        # Preserve title-cased names, headings and all-caps tokens.
        if original[1:] != original[1:].lower():
            return original
        replacement = _MANUSCRIPT_EDITS.get(original.lower(), match.group(1) if match.lastindex else original)
        replacement = _preserve_case(original, replacement)
        changes.append(f"copyedit: '{original}' -> '{replacement}'")
        return replacement

    clean = _MANUSCRIPT_WORDING.sub(replace, text) if rewrite else text
    return _REPEATED_ARTICLE.sub(replace, clean)
