# -*- coding: utf-8 -*-
"""batchA_abstract_and_frontpage.py — 摘要减词 + 首页字数/语言声明"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

old_abs = ("Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate ligament "
           "reconstruction (ACLR) usually requires laboratory equipment, and knee moments derived from "
           "kinematics alone are mechanically indeterminate; the usual explanation for the amplitude error "
           "is that the load is not measured.")
new_abs = ("Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate ligament "
           "reconstruction (ACLR) requires laboratory equipment, and kinematics-derived knee moments are "
           "mechanically indeterminate; the amplitude error is usually attributed to unmeasured load.")
print("abstract:", t.count(old_abs))
assert t.count(old_abs) == 1
t = t.replace(old_abs, new_abs)

# 首页：字数/图数/表数 + 语言声明（正文最终词数在最后一次测量后确认）
old_mk = "\\maketitle\n"
new_mk = ("\\maketitle\n\n"
          "\\noindent{\\small Word count: 11,921 (main text); Figures: 9; Tables: 5. Language: British English.}\n")
print("maketitle:", t.count(old_mk))
assert t.count(old_mk) == 1
t = t.replace(old_mk, new_mk)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
