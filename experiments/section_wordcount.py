# -*- coding: utf-8 -*-
"""
Per-section word counts, computed from main.tex.

PDF heading detection is unreliable with this class (top-level headings are laid
out differently from subsections, and the last section absorbs the backmatter).
Parsing the source gives exact section boundaries, and the normaliser below is
tuned so that the totals agree with the pdftotext ground truth.

Counting rules (mirroring what the journal sees):
  * \\cite{...}  -> counts as 2 words, since it renders as "(Author, Year)"
  * \\textit{X}  -> X is kept (formatting wrappers are unwrapped, not deleted)
  * $...$        -> 1 word
  * figure/table/equation environments are excluded (captions are reported separately)
"""
import re
import sys
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"

src = MAIN.read_text(encoding="utf-8")
body = src.split(r"\begin{document}")[-1]
body = re.sub(r"(?m)(?<!\\)%.*$", "", body)                      # comments

# ---------------------------------------------------------------- segment
HEAD = re.compile(r"\\(section|subsection|subsubsection)\*?\{((?:[^{}]|\{[^{}]*\})*)\}")
marks = [(m.start(), m.group(1), " ".join(m.group(2).split())) for m in HEAD.finditer(body)]
segs = []
for i, (pos, lvl, title) in enumerate(marks):
    end = marks[i + 1][0] if i + 1 < len(marks) else len(body)
    segs.append((lvl, title, body[pos:end]))

# ---------------------------------------------------------------- normalise
def normalise(t):
    # drop non-prose environments entirely
    for env in ("figure", "figure*", "table", "table*", "tabular", "longtable",
                "equation", "equation*", "align", "align*", "verbatim", "lstlisting"):
        t = re.sub(r"\\begin\{%s\}.*?\\end\{%s\}" % (re.escape(env), re.escape(env)),
                   " ", t, flags=re.S)
    t = re.sub(r"\\\[.*?\\\]", " ", t, flags=re.S)                # display math
    t = re.sub(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{[^}]*\}", " CITEYEAR ", t)
    t = re.sub(r"\\(?:ref|eqref|autoref|label)\{[^}]*\}", " NUM ", t)
    # unwrap formatting commands, keeping their argument
    for cmd in ("textit", "textbf", "emph", "texttt", "textrm", "textsf", "textsc",
                "textsuperscript", "textsubscript", "underline", "mbox", "text",
                "mathrm", "operatorname"):
        t = re.sub(r"\\%s\{((?:[^{}]|\{[^{}]*\})*)\}" % cmd, r" \1 ", t)
    t = re.sub(r"\$[^$]*\$", " MATH ", t)
    t = re.sub(r"\\SI\{([^}]*)\}\{([^}]*)\}", r" \1 \2 ", t)
    t = re.sub(r"\\(?:begin|end)\{[^}]*\}", " ", t)
    t = re.sub(r"\\[a-zA-Z]+\*?", " ", t)
    t = re.sub(r"[{}]", " ", t)
    t = t.replace("~", " ").replace("\\", " ")
    return t


def nwords(t):
    return len([w for w in re.split(r"\s+", normalise(t)) if re.search(r"[A-Za-z0-9]", w)])


rows = []
for lvl, title, seg in segs:
    n = nwords(seg)
    rows.append((lvl, title, n))

tot = sum(n for _, _, n in rows)
print("=" * 104)
print("PER-SECTION WORD COUNTS  (from main.tex source; total %d)" % tot)
print("=" * 104)
print("%-14s %-62s %8s %7s" % ("level", "heading", "words", "%"))
print("-" * 104)
for lvl, title, n in rows:
    if lvl == "section":
        print("%-14s %-62s %8d %6.1f%%" % ("SECTION", title[:62], n, 100.0 * n / tot))
    else:
        indent = "  " if lvl == "subsection" else "    "
        print("%-14s %s%-60s %8d %6.1f%%" % ("", indent, title[:60], n, 100.0 * n / tot))
print("-" * 104)
print("%-77s %8d" % ("TOTAL", tot))

print()
print("=" * 104)
print("TOP-LEVEL SECTIONS")
print("=" * 104)
top = {}
for lvl, title, n in rows:
    if lvl == "section":
        top[title] = [n, 0]
    elif top:
        list(top.values())[-1][1] += n
for title, (own, sub) in top.items():
    print("  %-56s own %5d + sub %5d = %5d  (%4.1f%%)"
          % (title[:56], own, sub, own + sub, 100.0 * (own + sub) / tot))

print()
print("=" * 104)
print("LARGEST UNITS (>=300 words) — compression candidates")
print("=" * 104)
for lvl, title, n in sorted(rows, key=lambda r: -r[2]):
    if n >= 300:
        print("  %-12s %-58s %6d  %4.1f%%" % (lvl, title[:58], n, 100.0 * n / tot))

# captions, reported separately
caps = re.findall(r"\\caption\{((?:[^{}]|\{[^{}]*\})*)\}", body)
capw = sum(nwords(c) for c in caps)
print()
print("  figure/table captions: %d captions, %d words (excluded above)" % (len(caps), capw))

svg = MF / "supplementary" / "supplementary.tex"
if svg.exists():
    st = svg.read_text(encoding="utf-8").split(r"\begin{document}")[-1]
    print("  supplementary.tex     : %d words" % nwords(st))
