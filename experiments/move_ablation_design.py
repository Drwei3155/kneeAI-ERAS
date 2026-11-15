# -*- coding: utf-8 -*-
"""
Move the ablation *design* subsection to the supplementary material.

The ablation results (§3.7, ~980 words) stay in the main text because they carry
the paper's central mechanistic claim; only the design recipe (feature subsets,
hyperparameters, split) moves, which is textbook supplementary content.
"""
import re
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
SUP = MF / "supplementary" / "supplementary.tex"

text = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_ablation_move")

HEAD = re.compile(r"\\(section|subsection|subsubsection)\*?\{((?:[^{}]|\{[^{}]*\})*)\}")
marks = [(m.start(), m.group(1), " ".join(m.group(2).split())) for m in HEAD.finditer(text)]
TITLE = "Ablation Design: Separating the Physical and Learned Contributions"
hit = [(p, l, ti, (marks[i + 1][0] if i + 1 < len(marks) else len(text)))
       for i, (p, l, ti) in enumerate(marks) if ti == TITLE]
if len(hit) != 1:
    raise SystemExit("!! expected exactly one %r, found %d" % (TITLE, len(hit)))
pos, lvl, ti, end = hit[0]
seg = text[pos:end].rstrip()
print("removing %d words from main.tex" % len(seg.split()))

POINTER = (
    "\\subsection{Ablation Design: Separating the Physical and Learned Contributions}\n\n"
    "To determine what the learned correction contributes beyond the physical model, and what the "
    "physical model contributes beyond the learned correction, we conducted a controlled ablation "
    "on the correction model's own 15-feature set. The three feature-subset conditions, the shared "
    "hyperparameters and the train/validation split are specified in Supplementary Section~S8.\n\n\n"
)
text = text[:pos] + POINTER + text[end:]
MAIN.write_text(text, encoding="utf-8")

# ---------------------------------------------------------------- append to supplementary
sup = SUP.read_text(encoding="utf-8")
body = seg
body = re.sub(r"^\\subsection\{" + re.escape(TITLE) + r"\}", "", body).strip()
body = re.sub(r"Section~\\ref\{([^}]*)\}", "the main text", body)

BLOCK = (
    "\n\n\\section*{S8. Ablation design}\n\n"
    "\\noindent\\textit{Design of the ablation reported in the main text.}\n\n"
    + body + "\n"
)
if "\\section*{S8." in sup:
    raise SystemExit("!! S8 already present")
sup = sup.replace("\n\n\\end{document}", BLOCK + "\n\n\\end{document}")
SUP.write_text(sup, encoding="utf-8")

print("appended S8 (%d words) to supplementary.tex" % len(body.split()))
print("main.tex chars %d -> %d" % (len(shutil.os.path.getsize(MAIN) and 0) or 0, len(text)))
