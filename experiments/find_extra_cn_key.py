#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""find_extra_cn_key.py — 找出中文稿中英文稿没有的键"""
import io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_bib_consistency import parse, E, CN

en, _ = parse(os.path.join(E, "main.bbl"))
cn, _ = parse(os.path.join(CN, "main_Chinese.tex"))
cj, _ = parse(os.path.join(CN, "main_CJTER.tex"))

for name, d in (("main_Chinese", cn), ("main_CJTER", cj)):
    extra = sorted(set(d) - set(en))
    print("%s: 越界键 %s" % (name, extra or "无"))
    for k in extra:
        print("     %s" % d[k][:200])
