#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""show_abstract.py — 展示改后的标题、摘要、引言理论链"""
import io, os, re, textwrap

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()

def show(title, seg, width=112):
    print("=" * width)
    print(title)
    print("=" * width)
    for line in textwrap.wrap(re.sub(r"\s+", " ", seg), width):
        print(line)
    print()

m = re.search(r"\\title\{(.*?)\}", t, re.S)
show("【新标题】", m.group(1))

ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S).group(1)
show("【新摘要 — 全文】", ab)

intro = t[t.find("\\section{Introduction}"):t.find("\\section{Materials and Methods}")]
# 只展示理论链那一段
i = intro.find("Estimating joint moments from kinematics alone is, more precisely")
j = intro.find("We address this question")
show("【新增理论链段落】", intro[i:j])
show("【重写后的研究问题与贡献段】", intro[j:])
