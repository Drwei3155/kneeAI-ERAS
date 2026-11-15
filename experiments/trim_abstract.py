#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""trim_abstract.py — 把摘要压到 350 词以内（−20 词左右）"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

REPS = [
    ("Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate "
     "ligament reconstruction (ACLR) remains confined to laboratories by the cost of "
     "isokinetic dynamometry and instrumented gait analysis. Deriving knee moments from "
     "kinematics alone is mechanically indeterminate, and the standard explanation for the "
     "resulting amplitude error is that the external load is not measured.",
     "Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate "
     "ligament reconstruction (ACLR) usually requires laboratory equipment, and deriving "
     "knee moments from kinematics alone is mechanically indeterminate; the standard "
     "explanation for the resulting amplitude error is that the external load is not "
     "measured."),
    ("(97 trials); it was applied unchanged to the other six subjects (593 trials) and "
     "retrained leave-one-subject-out.",
     "(97 trials), applied unchanged to the other six subjects (593 trials) and retrained "
     "leave-one-subject-out."),
    ("A single scalar fitted on the other trials of the session recovered pooled RMSE to "
     "21.78~N$\\cdot$m.",
     "A single scalar fitted on the session's other trials reached 21.78~N$\\cdot$m."),
]

for old, new in REPS:
    n = t.count(old)
    print("count", n, "|", old[:60])
    assert n == 1
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("written")
