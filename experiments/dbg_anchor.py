#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dbg_anchor.py — 查看引言末段的真实字符"""
import io, os, re

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()

for probe in ("systematically quantified",
              "Prior work has separately assessed",
              "inverse dynamics reference"):
    i = t.find(probe)
    print("%-42s @ %s" % (probe, i))

i = t.find("systematically quantified")
if i > 0:
    print()
    print("=== 该处前后 420 字符 (repr) ===")
    print(repr(t[i - 180:i + 240]))
