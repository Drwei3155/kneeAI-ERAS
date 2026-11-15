# -*- coding: utf-8 -*-
"""audit_fixes4.py — 第二轮：Methods 旧框架措辞 + 语法 + Intro 断言收窄"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

reps = [
    # 1) 语法：列表里出现两个 and
    ("the non-standing posture factor (0.15), and the thigh gravitational contribution factor (0.30), and the 0.5 factor applied to the ground-reaction moment term.",
     "the non-standing posture factor (0.15), the thigh gravitational contribution factor (0.30), and the 0.5 factor applied to the ground-reaction moment term."),
    # 2) Methods 旧框架：GBM "补偿了 GRF 缺失" -> 设计意图（结果已证明未做到）
    ("The inclusion of hip and ankle kinematic context alongside angular accelerations allowed the GBM to implicitly compensate for the absence of measured ground reaction forces and unmodelled antagonist co-contraction. Since the pipeline forgoes force plates, the underlying physical system is underdetermined, and the GBM acts as a data-driven surrogate to constrain these missing boundary conditions.",
     "The inclusion of hip and ankle kinematic context alongside angular accelerations was intended to let the GBM compensate for the absence of measured ground reaction forces and unmodelled antagonist co-contraction. Since the pipeline forgoes force plates, the underlying physical system is underdetermined, and the GBM was intended as a data-driven surrogate for these missing boundary conditions."),
    # 3) Intro 断言收窄：与"载荷替换阴性"的结果一致
    ("The error in an EMG-free, force-plate-free pipeline is thus not primarily an engineering shortfall to be corrected away, but the expected consequence of missing information.",
     "The error in an EMG-free, force-plate-free pipeline is therefore expected to reflect the information that is missing, but which missing source dominates, and whether the resulting error is a scale, a waveform, or both, has to be measured rather than assumed."),
]
for old, new in reps:
    c = t.count(old)
    print(c, old[:60])
    assert c == 1
    t = t.replace(old, new)
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
