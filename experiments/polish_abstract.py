#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""polish_abstract.py — 摘要三处措辞（词数净 +0）"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

REPS = [
    ("(3)~transfers that correction to new subjects without retraining, and (4)~owes its "
     "amplitude error to the missing load.",
     "(3)~transfers that correction to new subjects without retraining, and (4)~whether "
     "the amplitude error is attributable to the missing load."),
    ("sign test $p$~$<$~0.001) and left the peak error at 85\\%.",
     "sign test $p$~$<$~0.001) leaving the peak error at 85\\%."),
    ("but reduced to a two-parameter rescaling (21.96 versus 22.00~N$\\cdot$m, 0.2\\%)",
     "but collapsed to a two-parameter rescaling (21.96 versus 22.00~N$\\cdot$m, 0.2\\%)"),
    ("this configuration supports population-level screening only, in seven healthy adults "
     "during level walking.",
     "this configuration, tested in seven healthy adults during level walking, supports "
     "population-level screening only."),
]
for old, new in REPS:
    n = t.count(old)
    print("count", n, "|", old[:55])
    assert n == 1
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("written")
