# -*- coding: utf-8 -*-
"""Final trim: condense a Results-restating paragraph and relocate one caveat subsection."""
import re
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
SUP = MF / "supplementary" / "supplementary.tex"
t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_final_trim")


def flex(s):
    return re.compile(r"\s+".join(re.escape(w) for w in s.split()))


# 1) §4.2 ablation paragraph restates §3.7 numbers verbatim
old1 = ("The ablation also establishes what the pipeline's accuracy is and is not attributable to. "
        "The physical backbone is not decorative: removing its two outputs from the correction "
        "model's feature set costs 4.61~N$\\cdot$m of RMSE (21.0\\%), and permuting the physical "
        "model's estimated moment raises RMSE by 36.91~N$\\cdot$m, roughly 1.6 times the combined "
        "contribution of all 13 kinematic descriptors and 7.2 times the strongest single one.")
new1 = ("The ablation also establishes what the pipeline's accuracy is and is not attributable to. "
        "The physical backbone is not decorative: removing its two outputs from the correction "
        "model's feature set costs 21.0\\% of the RMSE reduction, and permuting the physical "
        "model's estimated moment raises RMSE 7.2 times as much as the strongest single kinematic "
        "descriptor.")
hits = list(flex(old1).finditer(t))
if len(hits) == 1:
    t = t[:hits[0].start()] + new1 + t[hits[0].end():]
    print("  [ OK ] section 4.2 ablation paragraph   %+d words" % (len(new1.split()) - len(old1.split())))
else:
    print("  [SKIP] section 4.2 ablation paragraph (matched %d)" % len(hits))

# 2) relocate "Training--Evaluation Data Considerations" to supplementary S9
HEAD = re.compile(r"\\(section|subsection|subsubsection)\*?\{((?:[^{}]|\{[^{}]*\})*)\}")
marks = [(m.start(), m.group(1), " ".join(m.group(2).split())) for m in HEAD.finditer(t)]
TITLE = "Training--Evaluation Data Considerations"
hit = [(p, (marks[i + 1][0] if i + 1 < len(marks) else len(t)))
       for i, (p, l, ti) in enumerate(marks) if ti == TITLE]
if len(hit) == 1:
    pos, end = hit[0]
    seg = t[pos:end].rstrip()
    t = t[:pos] + t[end:]
    print("  [ OK ] relocated '%s' (%d words)" % (TITLE, len(seg.split())))
    sup = SUP.read_text(encoding="utf-8")
    seg2 = re.sub(r"^\\subsection\{" + re.escape(TITLE) + r"\}", "", seg).strip()
    seg2 = re.sub(r"Section~\\ref\{([^}]*)\}", "the main text", seg2)
    block = ("\n\n\\section*{S9. Training--evaluation data considerations}\n\n"
             + seg2 + "\n")
    sup = sup.replace("\n\n\\end{document}", block + "\n\n\\end{document}")
    SUP.write_text(sup, encoding="utf-8")
    print("         appended to supplementary.tex as S9")
else:
    print("  [SKIP] '%s' (matched %d)" % (TITLE, len(hit)))

MAIN.write_text(t, encoding="utf-8")
print("done")
