# -*- coding: utf-8 -*-
"""
Fix the remaining mismatch found by closing the bidirectional-audit gap.

The manuscript said the pipeline "tolerates the 3--5 deg noise typical of
single-camera markerless pose estimation", citing Stenum 2021 and Kanko 2021.
But Stenum reports mean absolute errors of 4.0 deg (hip), 5.6 deg (knee) and
7.4 deg (ankle) - so 3--5 deg is NOT the typical range, it is the lower part of it.
The noise-injection experiment only tested up to sigma = 5 deg.

Reworded to claim exactly what was demonstrated: tolerance up to 5 deg, which
sits within the reported range.
"""
import re
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
FILES = {
    "main.tex": MF / "main.tex",
    "main_Chinese.tex": MF / "archive" / "CJTER_Chinese" / "main_Chinese.tex",
    "main_CJTER.tex": MF / "archive" / "CJTER_Chinese" / "main_CJTER.tex",
}

EN_OLD = ("The pipeline therefore tolerates the 3--5$^{\\circ}$ noise typical of single-camera "
          "markerless pose estimation \\citep{stenum2021twodim, kanko2021concurrent} without "
          "exceeding the uncorrected baseline, supporting the ``markerless-compatible'' "
          "designation used here.")
EN_NEW = ("The pipeline therefore tolerates up to 5$^{\\circ}$ of added kinematic noise---the "
          "lower part of the range reported for single-camera markerless pose estimation "
          "\\citep{stenum2021twodim, kanko2021concurrent}---without exceeding the uncorrected "
          "baseline, supporting the ``markerless-compatible'' designation used here.")

edits = []
for name, p in FILES.items():
    t = p.read_text(encoding="utf-8")
    shutil.copy2(p, p.with_suffix(p.suffix + ".bak_before_noise_wording"))
    n = t.count(EN_OLD)
    print("%-18s 英文原句出现 %d 次" % (name, n))
    if n == 1:
        t = t.replace(EN_OLD, EN_NEW)
        p.write_text(t, encoding="utf-8")
        edits.append(name)

# Chinese counterparts: search for the 3--5 deg phrasing
print()
for name, p in FILES.items():
    if not name.startswith("main_"):
        continue
    t = p.read_text(encoding="utf-8")
    for pat in [r"3--5\$?\^\{?\\circ\}?\$?\s*噪声", r"3--5°\s*噪声", r"3--5 度噪声",
                r"单相机无标记姿态估计.{0,40}噪声"]:
        for m in re.finditer(pat, t):
            print("%-18s 中文命中: %s" % (name, " ".join(
                t[max(0, m.start() - 120):m.end() + 160].split())[:260]))
