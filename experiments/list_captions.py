# -*- coding: utf-8 -*-
"""list_captions.py — 打印所有图的 caption 文本"""
import io
import re

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

for m in re.finditer(r"\\caption\{", t):
    start = m.end()
    depth = 1
    i = start
    while depth > 0:
        if t[i] == "{":
            depth += 1
        elif t[i] == "}":
            depth -= 1
        i += 1
    body = t[start:i - 1]
    label = ""
    lab = re.search(r"\\label\{([^}]+)\}", t[i:i + 120])
    if lab:
        label = lab.group(1)
    print("=" * 30, label)
    print(body.replace("\n", " ")[:900])
    print()
