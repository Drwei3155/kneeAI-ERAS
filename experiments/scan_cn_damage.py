#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_cn_damage.py — 精确扫描中文稿中的 \\r\\ref 类损坏"""
import os, glob, re

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
files = sorted(set(
    glob.glob(os.path.join(D, "*.tex")) +
    glob.glob(os.path.join(D, "archive", "**", "*.tex"), recursive=True) +
    glob.glob(os.path.join(D, "archive", "**", "*.md"), recursive=True)
))

B = "\\"
# 候选损坏形态
PATS = [
    ("literal \\r\\ref  ", B + "r" + B + "ref{"),
    ("literal \\r+cmd  ", B + "r" + B),
    ("literal \\n+cmd  ", B + "n" + B),
    ("literal \\t+cmd  ", B + "t" + B),
    ("NUL             ", chr(0)),
    ("stray CR mid-line", None),
]

for f in files:
    raw = open(f, "rb").read()
    t = raw.decode("utf-8", "replace")
    hits = {}
    for name, pat in PATS:
        if pat is None:
            # CR 不在行尾
            n = len(re.findall(chr(13) + r"(?!\n)", t))
            if n:
                hits[name] = n
        else:
            n = t.count(pat)
            if n:
                hits[name] = n
    if hits:
        print("=" * 78)
        print(os.path.relpath(f, D))
        for k, v in hits.items():
            print("   %-18s x%d" % (k, v))
        # 逐处上下文
        idx = 0
        while True:
            i = t.find(B + "r" + B, idx)
            if i < 0:
                break
            print("   @%d  ...%s..." % (i, t[max(0, i - 45):i + 45].replace("\r", "<CR>").replace("\n", "<LF>")))
            idx = i + 1
