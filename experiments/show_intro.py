#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""show_intro.py — 完整打印引言四段 (按硬换行折行, 避免截断)"""
import io, os, re, textwrap

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
i = t.find("\\section{Introduction}")
j = t.find("\\section{Materials and Methods}")
intro = t[i:j]
paras = [p.strip() for p in re.split(r"\r?\n\r?\n", intro) if p.strip()]
for n, p in enumerate(paras, 1):
    w = len(re.findall(r"[A-Za-z][A-Za-z\-']+", p))
    print("=" * 100)
    print("段 %d  (%d 词)  [%d 字符]" % (n, w, len(p)))
    print("=" * 100)
    for line in textwrap.wrap(re.sub(r"\s+", " ", p), 118):
        print(line)
    print()
