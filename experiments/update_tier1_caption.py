# -*- coding: utf-8 -*-
"""update_tier1_caption.py — 与新图一致的 Figure 2 图注"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

old = (r"\caption{Tier~1 kinematic processing fidelity results across 208 trials (96,107 frames) for subject AB06." "\n"
       r"\textbf{(A)} Frame-wise knee angle errors (processed minus raw IK reference), showing near-zero distortion introduced by Savitzky-Golay filtering." "\n"
       r"\textbf{(B)} Error distribution histograms for knee angle; dashed red lines indicate $\pm$0.5$^{\circ}$ thresholds." "\n"
       r"RMSE = 0.082~$\pm$~0.096$^{\circ}$; ICC(2,1)~$\approx$~1.000.}")

new = (r"\caption{Tier~1 kinematic processing fidelity across 208 trials (96,107 frames) for subject AB06." "\n"
       r"\textbf{(A)} Frame-wise knee angle error (processed minus raw IK reference), time-normalised to each trial and summarised across all trials as the median (solid line) with the 5th--95th percentile band (shaded)." "\n"
       r"\textbf{(B)} Distribution of the same frame-wise errors on a logarithmic count axis; the dashed line marks zero and the dotted lines the 95\% limits of agreement ($\pm$0.16$^{\circ}$). The axis span ($\pm$0.5$^{\circ}$) is the acceptance threshold, within which 99.4\% of frames lie." "\n"
       r"RMSE = 0.082~$\pm$~0.096$^{\circ}$; ICC(2,1)~$\approx$~1.000.}")

print(t.count(old))
assert t.count(old) == 1
io.open(P, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("ok")
