# -*- coding: utf-8 -*-
"""audit_fixes5.py — 修正 0.079/0.052 的真实差异原因（训练域 vs 留出域）"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

old = ("That slope should not be read as a physical gain: with a correlation of only 0.085 it is "
       "attenuated by the mismatch between the two waveforms, and a direct fit on the engine's torque "
       "series gives 0.052 (Section~\\ref{sec:calibration}).")
new = ("That slope is the coefficient fitted on the training corpus; a fit on the held-out frames gives "
       "0.052 (Section~\\ref{sec:calibration}), the difference reflecting the distribution shift between "
       "the ramp and stair training corpus and level walking (Supplementary Section~S9). Neither "
       "coefficient should be read as a physical gain: on the held-out frames, where the correlation is "
       "only 0.085, the slope is attenuated by the mismatch between the two waveforms.")

print(t.count(old))
assert t.count(old) == 1
io.open(P, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("ok")
