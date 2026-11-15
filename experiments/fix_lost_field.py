#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_lost_field.py — 恢复被误删的 missing_GRF_reason 字段名"""
import io, os, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

OLD = ("The per-frame missing-GRF mask was zero throughout for both subjects, so the two were subject "
       "to the same mask.")
NEW = ("The per-frame \\texttt{missing\\_GRF\\_reason} field recorded zero missing-GRF frames throughout "
       "for both subjects, so the two were subject to the same mask.")

if OLD in t:
    t = t.replace(OLD, NEW, 1)
    io.open(P, "w", encoding="utf-8", newline="").write(t)
    print("已恢复 missing_GRF_reason 字段名")
else:
    # 可能已被改过
    if "missing\\_GRF\\_reason" in t:
        print("字段名已存在, 无需修复")
    else:
        print("[FAIL] 未找到待修复文本")
        i = t.find("missing-GRF mask")
        print("  附近:", repr(t[max(0, i - 120):i + 120]) if i > 0 else "(未找到)")
        sys.exit(1)
