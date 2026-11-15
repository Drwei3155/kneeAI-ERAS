#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""step6b_fix.py — 删除两处冗余句 (去除尾随空格, 补 import re)"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

def wc(x): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", x))
before = wc(t)

# 不带尾随空格
A = ("This evaluation was conducted on splits~0 and~1, which were entirely withheld from GBM training "
     "(splits~2--4), ensuring strict independence between training and evaluation sets.")
B = ("The cross-subject interpretation of these results is provided in "
     "Section~\\ref{sec:crosssubject}.")

n = 0
for s in (A, B):
    print("  %s : %s" % (s[:44], "命中" if s in t else "未命中"))
    if s in t:
        t = t.replace(s, "", 1); n += 1

# 清理因删除留下的多余空行
t = re.sub(r"(\r\n){3,}", "\r\n\r\n", t)

io.open(P, "w", encoding="utf-8", newline="").write(t)
after = wc(t)
print("\n删除 %d 处; 全文 %d -> %d 词; 距 12,000 目标 %d 词" % (n, before, after, max(0, after - 12000)))
