#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""show_new_refs.py — 打印 7 条新文献的完整字段 (供转 GB/T 7714)"""
import io, os, re

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
b = io.open(os.path.join(E, "references", "library.bib"), encoding="utf-8").read()
KEYS = ["crowninshield1981physiologically", "erdemir2007model", "degroote2016indeterminate",
        "sartori2014hybrid", "tanghe2019probabilistic", "imaninejad2020capacity",
        "kim2009assessment"]
for k in KEYS:
    m = re.search(r"@\w+\{" + re.escape(k) + r",(.*?)\n\}", b, re.S)
    if not m:
        print("[缺失] %s" % k); continue
    body = m.group(1)
    def fld(name):
        mm = re.search(name + r"\s*=\s*\{(.*?)\}\s*,?\s*\n", body, re.S)
        return re.sub(r"\s+", " ", mm.group(1)).strip() if mm else "?"
    print("=" * 88)
    print("%s" % k)
    print("  title  : %s" % fld("title"))
    print("  author : %s" % fld("author"))
    print("  journal: %s" % fld("journal"))
    print("  volume : %s   number: %s   pages: %s   year: %s"
          % (fld("volume"), fld("number"), fld("pages"), fld("year")))
    print("  doi    : %s" % fld("doi"))
