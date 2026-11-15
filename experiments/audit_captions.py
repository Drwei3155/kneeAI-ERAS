#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_captions.py — 逐图注分析: 词数 + 与正文重复的部分
================================================================================
Frontiers 图注通常 60-80 词。当前有 3 个超过 100 词, 且大量重复正文已述内容。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))

caps = re.findall(r"\\caption\{(.*?)\n\\label\{([^}]*)\}", t, re.S)
print("=" * 92)
print("图注分析 (共 %d 个)" % len(caps))
print("=" * 92)
tot = 0
for n, (c, lab) in enumerate(caps, 1):
    w = wc(c); tot += w
    flag = "  <-- 偏长" if w > 95 else ""
    print("  %2d. %-26s %4d 词%s" % (n, lab, w, flag))
print("  合计 %d 词" % tot)

print()
print("=" * 92)
print("偏长图注的完整内容 (供精简)")
print("=" * 92)
for n, (c, lab) in enumerate(caps, 1):
    if wc(c) <= 95:
        continue
    print()
    print("--- %s (%d 词) ---" % (lab, wc(c)))
    print(re.sub(r"\s+", " ", c).strip())
