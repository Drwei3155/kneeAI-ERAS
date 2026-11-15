# -*- coding: utf-8 -*-
"""
Fix three defects found by the submission-quality audit:

 1. WRONG CROSS-REFERENCE: "Full extraction-fidelity checks are reported in
    Supplementary Note~S2" — but extraction fidelity is S3; S2 is the
    implementation inconsistency. Fix to S3.
 2. NAMING: "Supplementary Note~S2" -> "Supplementary Section~S2" (8 other
    references already use "Section").
 3. ORPHANED SECTIONS: S1 (Reproducibility) and S3 were never cited from the
    main text. S3 gets its citation via fix 1; S1 gets one in the Data
    Availability statement.
 4. COVER LETTER overstates the GRF finding: it says the near-zero GRF
    correlation "explains" the amplitude compression, while the manuscript
    explicitly calls it a hypothesis ("remains a hypothesis", "not a
    demonstrated cause"). Soften the cover letter.
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
COV = MF / "cover_letter.tex"

t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_sxref_fix")
c = COV.read_text(encoding="utf-8")
shutil.copy2(COV, MF / "cover_letter.tex.bak_before_sxref_fix")

EDITS_MAIN = [
    # 1. wrong pointer: extraction fidelity is S3, not S2
    ("Full extraction-fidelity checks are reported in Supplementary Note~S2.",
     "Full extraction-fidelity checks are reported in Supplementary Section~S3.",
     "wrong pointer S2->S3 (extraction fidelity)"),
    # 2. naming consistency
    ("unifying the two paths remains a required correction (Supplementary Note~S2).",
     "unifying the two paths remains a required correction (Supplementary Section~S2).",
     "naming: Note->Section (S2)"),
]

print("=" * 96)
print("main.tex")
print("=" * 96)
for old, new, label in EDITS_MAIN:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-46s found %d" % (label, n))
        continue
    t = t.replace(old, new)
    print("  [ OK ] %s" % label)

# 3. give S1 a citation from the Data Availability statement
m = None
import re
m = re.search(r"(The BiomechEngine pipeline source code[^.]*\.)", t)
if m:
    seg = m.group(1)
    if "Supplementary Section~S1" not in seg:
        new_seg = seg.rstrip(".") + "; step-by-step reproduction instructions are given in Supplementary Section~S1."
        t = t.replace(seg, new_seg, 1)
        print("  [ OK ] S1 now cited from Data Availability")
else:
    print("  [WARN] Data Availability sentence not found; S1 still orphaned")

MAIN.write_text(t, encoding="utf-8")

# 4. cover letter: soften the causal claim
print()
print("=" * 96)
print("cover_letter.tex")
print("=" * 96)
COV_EDITS = [
    ("\\item \\textbf{We identify the limiting mechanism.} The estimated vertical ground\n"
     "        reaction force correlated essentially zero with the measured force\n"
     "        ($r$~=~0.016), indicating that the physical pathway carries no\n"
     "        trial-specific load information. This explains the amplitude compression\n"
     "        and identifies subject-specific load calibration, not a larger\n"
     "        correction model, as the prerequisite for clinical deployment.",
     "\\item \\textbf{We identify the most likely limiting mechanism.} The estimated\n"
     "        vertical ground reaction force correlated essentially zero with the\n"
     "        measured force ($r$~=~0.016), indicating that the physical pathway carries\n"
     "        no trial-specific load information. This is the most plausible explanation\n"
     "        for the amplitude compression --- we state it in the manuscript as a\n"
     "        hypothesis, not a demonstrated cause, because the current implementation\n"
     "        does not allow the load input to be corrected in isolation --- and it points\n"
     "        to subject-specific load calibration, rather than a larger correction model,\n"
     "        as the prerequisite for clinical deployment.",
     "cover letter: GRF softened to hypothesis"),
]
for old, new, label in COV_EDITS:
    n = c.count(old)
    if n != 1:
        print("  [SKIP] %-46s found %d" % (label, n))
        continue
    c = c.replace(old, new)
    print("  [ OK ] %s" % label)
COV.write_text(c, encoding="utf-8")
print()
print("done")
