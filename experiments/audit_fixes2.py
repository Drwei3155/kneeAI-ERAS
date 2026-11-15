# -*- coding: utf-8 -*-
"""audit_fixes2.py — 两处口径标注"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

reps = [
    ("Because the uncorrected physical model overestimates the moment by a systematic 38.96~N$\\cdot$m in this dataset, pooled RMSE is dominated by that bias and not by waveform fidelity",
     "Because the uncorrected physical model overestimates the moment by a pooled bias of 32.9~N$\\cdot$m (mean per-trial bias 39.0~N$\\cdot$m), pooled RMSE is inflated by that bias and not by waveform fidelity"),
    ("(median trial-peak 71.3~N$\\cdot$m, or 0.95~N$\\cdot$m/kg",
     "(across the 110 candidate trials, median trial-peak 71.3~N$\\cdot$m, or 0.95~N$\\cdot$m/kg"),
]
for old, new in reps:
    c = t.count(old)
    print(c, old[:60])
    assert c == 1
    t = t.replace(old, new)
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
