#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""show_section.py — 打印指定小节的完整内容 (按句子编号, 便于精简)"""
import io, os, re, sys, textwrap

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()

name = sys.argv[1] if len(sys.argv) > 1 else "Additional Limitations"
i = t.find("\\subsection{%s}" % name)
if i < 0:
    print("未找到小节:", name); sys.exit(1)
nxt = re.search(r"\\subsection\{|\\section", t[i + 10:])
j = i + 10 + (nxt.start() if nxt else len(t) - i - 10)
seg = t[i:j]
clean = re.sub(r"\s+", " ", seg).strip()
print("=" * 108)
print("小节: %s   (%d 词)" % (name, len(re.findall(r"[A-Za-z][A-Za-z\-']+", seg))))
print("=" * 108)
# 按句拆分编号
sents = re.split(r"(?<=[.!?])\s+(?=[A-Z\\$])", clean)
for n, s in enumerate(sents, 1):
    w = len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
    print("\n[S%d] (%d 词)" % (n, w))
    for line in textwrap.wrap(s, 104):
        print("  " + line)
