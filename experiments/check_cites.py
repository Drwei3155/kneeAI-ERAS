#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_cites.py — 核验三稿的 \\cite / \\bibitem 完整性"""
import io, re, os, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
CN = os.path.join(E, "archive", "CJTER_Chinese")

for label, path in (("main_Chinese.tex", os.path.join(CN, "main_Chinese.tex")),
                    ("main_CJTER.tex", os.path.join(CN, "main_CJTER.tex"))):
    t = io.open(path, encoding="utf-8", newline="").read()
    cites = re.findall(r"\\cite[a-z]*\{([^}]*)\}", t)
    keys = set()
    for c in cites:
        keys |= {x.strip() for x in c.split(",")}
    bib = set(re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", t))
    print("=== %s ===" % label)
    print("  \\cite 调用        = %d" % len(cites))
    print("  唯一引用键        = %d" % len(keys))
    print("  \\bibitem 条目     = %d" % len(bib))
    print("  引用未定义        = %s" % (sorted(keys - bib) or "无"))
    print("  定义未引用        = %s" % (sorted(bib - keys) or "无"))
    print()
