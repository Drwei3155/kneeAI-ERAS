#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_cjk_underscore.py — 修正上一步引入的两处排版/语法错误
================================================================================
1. 中文稿: 正文里直接写了 age_years —— "_" 在 LaTeX 中是数学模式下标, 触发
   "Missing $ inserted"。改为 \\texttt{age\\_years}。
2. 英文稿: 替换后出现 "...happened to be correct, This defect cannot have affected ..."
   —— 逗号 + 大写句首, 属语法破损。改为 "...correct. This defect ..."。
"""
import io, os, sys

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(D, "archive", "CJTER_Chinese")
miss = 0

for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    p = os.path.join(ZH, fn)
    t = io.open(p, encoding="utf-8", newline="").read()
    n = t.count("age_years")
    if n:
        t = t.replace("age_years", "\\texttt{age\\_years}")
        io.open(p, "w", encoding="utf-8", newline="").write(t)
        print("[%s] age_years -> \\texttt{age\\_years}  x%d" % (fn, n))
    else:
        print("[%s] 未找到 age_years" % fn)

pe = os.path.join(D, "main.tex")
te = io.open(pe, encoding="utf-8", newline="").read()
OLD = "happened to be correct, This defect cannot have affected the AB06 results"
NEW = "happened to be correct. This defect cannot have affected the AB06 results"
if OLD in te:
    te = te.replace(OLD, NEW, 1)
    io.open(pe, "w", encoding="utf-8", newline="").write(te)
    print("[main.tex] 语法破损已修复 (逗号+大写句首 -> 句号)")
else:
    print("[main.tex] !! 未找到破损片段"); miss += 1

# 顺带检查其他可能在正文中裸用的下划线标识符 (LaTeX 会当数学模式)
import re
for fn, path in (("main_Chinese.tex", os.path.join(ZH, "main_Chinese.tex")),
                 ("main_CJTER.tex", os.path.join(ZH, "main_CJTER.tex"))):
    t = io.open(path, encoding="utf-8", newline="").read()
    body = t.split("\\begin{thebibliography}")[0]
    # 去掉已经 \texttt{...} 或 \_ 或 $...$ 的部分后, 找残留的裸下划线
    stripped = re.sub(r"\\texttt\{[^}]*\}", "", body)
    stripped = re.sub(r"\\[a-zA-Z]+\{?|\$[^$]*\$", "", stripped)
    bare = re.findall(r"[A-Za-z]+_[A-Za-z]+", stripped)
    if bare:
        print("[%s] 仍有裸下划线标识符: %s" % (fn, sorted(set(bare))[:10]))

print("\n未命中: %d" % miss)
sys.exit(1 if miss else 0)
