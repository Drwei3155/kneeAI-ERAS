#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_coherence.py — 修正两处与新实验冲突/衔接不顺的句子"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

REPS = [
    # GRF 小节结尾：原称"载荷信息缺失即机制"，与替换实验结果冲突
    ("This is consistent with the Tier~2 findings, and it identifies the load input as the "
     "mechanism by which trial-specific information is lost.",
     "This is consistent with the Tier~2 findings, but the absence of trial-specific load "
     "information turns out not to be what limits accuracy: the substitution experiment in "
     "Section~\\ref{sec:loadsub} replaces the template with the measured force and finds no "
     "improvement."),
    # MDC 段：与上一句"不能直接比较"的转折
    ("It can also be compared with a decision margin:",
     "It can, however, be compared with a decision margin:"),
]

for old, new in REPS:
    n = t.count(old)
    print("count", n, "|", old[:60])
    assert n == 1
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("written")
