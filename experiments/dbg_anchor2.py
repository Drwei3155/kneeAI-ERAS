#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dbg_anchor2.py — 打印 10900-12500 的原始文本"""
import io, os

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
print(repr(t[10850:12520]))
