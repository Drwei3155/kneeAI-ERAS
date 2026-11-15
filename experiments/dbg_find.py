#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dbg_find.py — 定位 Results 段实际内容"""
import io, os, re

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()

i = t.find("\\textbf{Results:}")
print("'\\textbf{Results:}' @", i)
if i >= 0:
    seg = t[i:i + 300]
    print("  实际内容 repr(前300):")
    print("   ", repr(seg))

print()
j = t.find("\\textbf{Conclusion:}")
print("'\\textbf{Conclusion:}' @", j)

# 逐字符比对第一句
target = "Kinematic processing introduced negligible distortion (knee RMSE = 0.082"
k = t.find("Kinematic processing introduced negligible distortion")
print()
print("'Kinematic processing introduced negligible distortion' @", k)
if k >= 0:
    actual = t[k:k + len(target)]
    print("  实际:", repr(actual))
    print("  期望:", repr(target))
    for n, (a, b) in enumerate(zip(actual, target)):
        if a != b:
            print("  首个差异 @%d: 实际=%r(0x%04x) 期望=%r(0x%04x)" % (n, a, ord(a), b, ord(b)))
            break
    else:
        print("  前 %d 字符完全一致" % min(len(actual), len(target)))
