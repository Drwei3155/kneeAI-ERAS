# -*- coding: utf-8 -*-
"""audit_fixes3.py — 逻辑一致性收尾：screening 口径、load 措辞、标定提醒"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

reps = [
    # 结论/摘要：population-level -> group-level（与证据和已有句子一致）
    ("the configuration, tested in seven healthy adults walking, supports population-level screening only.",
     "the configuration, tested in seven healthy adults walking, supports group-level screening only."),
    ("The pipeline is envisioned as a population-level screening tool",
     "The pipeline is envisioned as a group-level screening tool"),
    ("the present configuration supports population-level screening only.",
     "the present configuration supports group-level screening only."),
    # 旧框架残留：把"载荷未定"改为"固定传递 + 偏置"
    ("The collapse of the learned correction into a global rescaling follows from the structure of the problem---an underdetermined load input and a feature set that carries no trial-specific timing---rather than from the particular anatomy of these two individuals.",
     "The collapse of the learned correction into a global rescaling follows from the structure of the problem: a fixed transfer from load to moment whose error is largely a bias, and a feature set that carries no trial-specific timing. It is not a property of the particular anatomy of these two individuals."),
    # 讨论中引用标定时补一句提醒，避免与 3.9 的"接近常数"脱节
    ("A single scalar fitted on other trials reproduces the same accuracy (Section~\\ref{sec:calibration}).",
     "A single scalar fitted on other trials reproduces the same accuracy (Section~\\ref{sec:calibration}), although that section also shows that the calibrated output is nearly constant."),
]
for old, new in reps:
    c = t.count(old)
    print(c, old[:60])
    assert c == 1
    t = t.replace(old, new)
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
