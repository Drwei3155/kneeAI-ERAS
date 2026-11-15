# -*- coding: utf-8 -*-
"""
(3) Add the missing logical bridge: why conclusions drawn from an arbitrary
    two-subject sample can still generalise — because the claim is about a
    mechanism, not about magnitudes.
(2) Compress the cover letter back to 3 pages.
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
COV = MF / "cover_letter.tex"

# ---------------------------------------------------------------- (3) bridge
t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_mechanism_bridge")

ANCHOR = ("The observed 49.7\\% RMSE improvement therefore reflects generalisation across "
          "different walking bouts and recording sessions, not cross-activity transfer.")
BRIDGE = (ANCHOR + "\n\nBecause the two subjects were taken arbitrarily rather than sampled "
          "(Section~\\ref{sec:dataset}), the accuracy values reported here are not population "
          "estimates. What we claim to generalise is the mechanism, not the magnitudes: the "
          "collapse of the learned correction into a global rescaling follows from the structure "
          "of the problem---an underdetermined load input and a feature set that carries no "
          "trial-specific timing---rather than from the particular anatomy of these two "
          "individuals.")

print("=" * 96)
print("(3) Discussion: mechanism-level bridge")
print("=" * 96)
if t.count(ANCHOR) == 1:
    t = t.replace(ANCHOR, BRIDGE, 1)
    MAIN.write_text(t, encoding="utf-8")
    print("  [ OK ] bridge added (%+d words)" % (len(BRIDGE.split()) - len(ANCHOR.split())))
else:
    print("  [SKIP] anchor found %d times" % t.count(ANCHOR))

# ---------------------------------------------------------------- (2) cover letter
c = COV.read_text(encoding="utf-8")
shutil.copy2(COV, MF / "cover_letter.tex.bak_before_shorten")

COV_EDITS = [
    # reviewer 3: shorten the conflict-of-interest parenthetical
    ("""(Note: Dr.\\ Uhlrich is an author of the OpenCap and OpenCap Monocular
        work cited in our Introduction. We cite that work as the state of the
        art against which we characterise our lighter pipeline; we are not
        affiliated with it. Editors may substitute another reviewer if they
        prefer.)""",
     """(Dr.\\ Uhlrich co-authored the OpenCap and OpenCap Monocular work we cite as
        the state of the art; we are not affiliated with it, and editors may
        substitute another reviewer.)""",
     "reviewer 3 note"),

    # journal-scope section
    ("""This manuscript aligns closely with the scope of \\textit{Frontiers in
Bioengineering and Biotechnology}, particularly the sections on Biomechanics
and Rehabilitation Engineering.
The work addresses a clinically relevant problem with a rigorous multi-level
assessment methodology and discusses both the capabilities and limitations of
the approach transparently.
We note that the study builds directly on Liu et al.\\ (2025), published in this
journal, whose Chinese adult isokinetic normative database was used as the
reference for the Tier~3 internal-consistency check.""",
     """The manuscript fits the Biomechanics and Rehabilitation Engineering sections.
It addresses a clinically relevant problem with a multi-level assessment and
discusses capabilities and limitations transparently, and it builds directly on
Liu et al.\\ (2025), published in this journal, whose normative database
underpins the Tier~3 internal-consistency check.""",
     "journal scope"),
]

print()
print("=" * 96)
print("(2) cover letter: shorten")
print("=" * 96)
for old, new, label in COV_EDITS:
    n = c.count(old)
    if n != 1:
        print("  [SKIP] %-24s found %d" % (label, n))
        continue
    c = c.replace(old, new)
    print("  [ OK ] %-24s %+d words" % (label, len(new.split()) - len(old.split())))
COV.write_text(c, encoding="utf-8")
