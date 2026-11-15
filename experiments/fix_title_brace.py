#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_title_brace.py — 修复中文稿标题多出的一个 }"""
import io, os, re, sys

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"

for f in ("main_Chinese.tex", "main_CJTER.tex"):
    p = os.path.join(D, f)
    t = io.open(p, encoding="utf-8", newline="").read()
    i = t.find("\\title{")
    if i < 0:
        print("%s: 无 \\title" % f); continue
    j = t.find("}", i)
    # 标题内容 (第一个 } 即结束)
    title = t[i:j + 1]
    after = t[j + 1:j + 6]
    print("%s" % f)
    print("   标题: %s" % title[:100])
    print("   标题后: %r" % after)
    if after.startswith("}"):
        t = t[:j + 1] + t[j + 2:]
        io.open(p, "w", encoding="utf-8", newline="").write(t)
        print("   -> 已删除多余 }")
    else:
        print("   -> 无多余 } (问题在别处)")
