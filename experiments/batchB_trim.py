# -*- coding: utf-8 -*-
"""batchB_trim.py — 精简 Discussion 中与 Liu 2025 的不可比段落，给正文留余量"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

old = ("The absolute RMSE of 26.78~N$\\cdot$m is not directly comparable to prediction errors reported for "
       "isokinetic peak torque from anthropometric features \\citep{liu2025normative}, because the two tasks differ. "
       "The present pipeline estimates the walking-phase moment waveform frame-by-frame from kinematics, whereas "
       "normative prediction models estimate a single maximal isokinetic value from demographic and anthropometric "
       "inputs. We therefore refrain from a numerical comparison and evaluate accuracy against the inverse dynamics "
       "reference alone.")
new = ("The absolute RMSE is not directly comparable to prediction errors for isokinetic peak torque from "
       "anthropometric features \\citep{liu2025normative}, because the tasks differ; we therefore evaluate accuracy "
       "against the inverse dynamics reference alone.")
print(t.count(old))
assert t.count(old) == 1
io.open(P, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("ok")
