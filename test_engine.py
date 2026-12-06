"""Quick engine sanity test: nondeterminism + rewrite coverage."""
import difflib

from humanizer import humanize

FLAGS = {k: True for k in [
    "Phrase Rewriting", "Contractions Swapping", "Synonym Swapping",
    "Determiner Swapping", "Sentence Fusion", "Clause & Word Reorder",
    "Transition Injection", "N-Gram Chain Breaking", "Discourse Rotation",
]}

TEXT = (
    "In today's fast-paced world, artificial intelligence plays a crucial role in "
    "the modern educational landscape. Furthermore, it is important to note that "
    "these tools utilize advanced algorithms to facilitate learning. The technology "
    "demonstrates numerous benefits for institutions. It helps students. It saves "
    "time. Moreover, educators can leverage these comprehensive solutions to "
    "streamline their workflow and delve into innovative methodologies that "
    "underscore the transformative potential of robust digital platforms."
)

outs = []
for i in range(2):
    out, rep = humanize(TEXT, 75, FLAGS, [], "conversational")
    outs.append(out)
    bw, aw = TEXT.lower().split(), out.lower().split()
    sm = difflib.SequenceMatcher(None, bw, aw, autojunk=False)
    changed = sum(max(i2 - i1, j2 - j1) for t, i1, i2, j1, j2 in sm.get_opcodes() if t != "equal")
    pct = round(100 * changed / max(1, len(aw)), 1)
    print(f"--- run {i + 1} | rewritten {pct}% | cliches {rep.before['ai_phrase_hits']} -> {rep.after['ai_phrase_hits']}")
    print(out)
    print()

print("RUNS DIFFER:", outs[0] != outs[1])
