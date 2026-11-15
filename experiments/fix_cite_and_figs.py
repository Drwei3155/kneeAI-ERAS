#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_cite_and_figs.py — 修复 (a) 丢失的 patoz 引用 (b) 两个未被正文引用的图
================================================================================
(a) patoz2021grf: 我在 step3-5 期间误删。中文稿仍引用它, 故英文稿必须恢复,
    否则三稿键集合出现"中文有英文无"的越界键。
(b) fig:fig3_scatter 与 fig:fig7_cross: 正文从未引用 (label 仅出现 1 次) —— 先前遗留。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()
ok = miss = 0

def rep(old, new, label):
    global t, ok, miss
    if old in t:
        t = t.replace(old, new, 1); ok += 1
        print("  [OK] %s" % label)
    else:
        miss += 1; print("  [未命中] %s" % label)

# (a) 恢复 patoz 引用
rep("which achieves substantially lower error in validation studies "
    "($\\leq$~6.5\\% of body weight)",
    "which achieves substantially lower error in validation studies "
    "($\\leq$~6.5\\% of body weight, \\citealt{patoz2021grf})",
    "恢复 \\citealt{patoz2021grf}")

# (b) 补 fig3_scatter 引用 (Tier 2 结果, 振幅压缩处)
rep("the fitted slope is far from unity",
    "the frame-level scatter of which is shown in Figure~\\ref{fig:fig3_scatter}, "
    "the fitted slope is far from unity",
    "补 fig:fig3_scatter 引用")

# (c) 补 fig7_cross 引用 (跨 trial 分析处)
rep("Direct between-trial analyses showed that the trial-mean moment across all frames",
    "Direct between-trial analyses (Figure~\\ref{fig:fig7_cross}) showed that the trial-mean "
    "moment across all frames",
    "补 fig:fig7_cross 引用")

io.open(P, "w", encoding="utf-8", newline="").write(t)
print("\n命中 %d, 未命中 %d" % (ok, miss))

# 校验
t2 = io.open(P, encoding="utf-8", newline="").read()
print("  patoz2021grf 出现 %d 次" % len(re.findall("patoz2021grf", t2)))
for lab in ("fig:fig3_scatter", "fig:fig7_cross"):
    n = len(re.findall(re.escape(lab), t2))
    print("  %s 出现 %d 次 (label 1 + 正文 %d)" % (lab, n, n - 1))
sys.exit(1 if miss else 0)
