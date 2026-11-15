#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""final_stats.py — 三稿最终规模统计"""
import io, re, os

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ROWS = [
    ("main.tex (EN)", os.path.join(D, "main.tex")),
    ("main_Chinese.tex", os.path.join(D, "archive", "CJTER_Chinese", "main_Chinese.tex")),
    ("main_CJTER.tex", os.path.join(D, "archive", "CJTER_Chinese", "main_CJTER.tex")),
]
print("%-18s %7s %9s %9s %7s %9s %9s" % ("稿件", "行", "汉字", "英文词", "\\cite", "bibitem", "图/表"))
for label, p in ROWS:
    t = io.open(p, encoding="utf-8", newline="").read()
    han = len(re.findall(r"[\u4e00-\u9fff]", t))
    words = len(re.findall(r"[A-Za-z][A-Za-z\-]+", t))
    cite = len(re.findall(r"\\cite[a-z]*\{", t))
    bib = len(re.findall(r"\\bibitem", t))
    figs = len(re.findall(r"\\begin\{figure", t))
    tabs = len(re.findall(r"\\begin\{table", t))
    print("%-18s %7d %9d %9d %7d %9d %9s" % (
        label, t.count("\n") + 1, han, words, cite, bib, "%d图/%d表" % (figs, tabs)))
