# -*- coding: utf-8 -*-
"""Finish Track B with whitespace-flexible matching (source has newlines inside captions)."""
import re
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_trackB2")


def flex(s):
    """Build a regex from literal text, tolerating any whitespace runs."""
    return re.compile(r"\s+".join(re.escape(w) for w in s.split()))


EDITS = [
    # caption 8
    ("The narrow spread of the point cloud along the $x$-axis is the signature of the amplitude "
     "compression discussed in Section~\\ref{sec:paradox}.", "", "caption 8"),
    # caption 10
    ("Maximum-torque coefficients were calibrated so that a reference 70~kg adult maps to the "
     "Liu~2025 population mean; Tier~3 is therefore a face-validity check, not an independent "
     "accuracy validation.", "", "caption 10"),
    # caption 11
    ("Between-trial correlations are modest, indicating that trial-to-trial magnitude ranking is "
     "only coarse at this stage.", "", "caption 11"),
]

print("=" * 96)
print("TRACK B (pass 2)")
print("=" * 96)
total = 0
for old, new, label in EDITS:
    rx = flex(old)
    hits = list(rx.finditer(t))
    if len(hits) != 1:
        print("  [SKIP] %-20s matched %d times" % (label, len(hits)))
        continue
    delta = len(new.split()) - len(old.split())
    total += delta
    t = t[:hits[0].start()] + new + t[hits[0].end():]
    print("  [ OK ] %-20s removed %3d words" % (label, -delta))

# tidy any doubled spaces / space-before-period introduced by the removals
t = re.sub(r"[ \t]{2,}", " ", t)
t = re.sub(r"\s+\.", ".", t)

MAIN.write_text(t, encoding="utf-8")
print("-" * 96)
print("  total: %+d source words" % total)
