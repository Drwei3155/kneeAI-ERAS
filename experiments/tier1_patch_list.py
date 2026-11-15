#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tier1_patch_list.py — 列出三稿需修正的每一处 (原文 -> 新文)
================================================================================
不修改文件, 只打印清单, 供人工确认后统一施工。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")
B = "\\"

FILES = [("main.tex", os.path.join(E, "main.tex")),
         ("main_Chinese.tex", os.path.join(ZH, "main_Chinese.tex")),
         ("main_CJTER.tex", os.path.join(ZH, "main_CJTER.tex"))]

# 按正则定位, 打印命中片段, 便于确认
PATS = {
 "窗口描述(min-floor)": r"min\(\$?" + B + B + r"?lfloor.*?21\)?[^,]{0,60}",
 "窗口描述(21样本)": r"21 ?个?样本[^。]{0,60}|window[^.]{0,50}21[^.]{0,40}",
 "Tier1范围(208)": r"[^.\n]{0,120}208[^.\n]{0,160}",
 "Tier1数值(膝0.12)": r"[^.\n]{0,80}0\.12[^.\n]{0,120}",
}
for name, path in FILES:
    print("=" * 100)
    print(name)
    print("=" * 100)
    t = io.open(path, encoding="utf-8", newline="").read()
    for label, pat in PATS.items():
        hits = []
        for m in re.finditer(pat, t):
            seg = re.sub(r"\s+", " ", m.group(0)).strip()
            if len(seg) > 8:
                line = t[: m.start()].count("\n") + 1
                hits.append((line, seg[:190]))
        if hits:
            print("\n  --- %s (%d 处) ---" % (label, len(hits)))
            seen = set()
            for line, seg in hits:
                if seg in seen:
                    continue
                seen.add(seg)
                print("   L%-4d %s" % (line, seg))
    print()
