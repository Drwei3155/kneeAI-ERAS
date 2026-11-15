#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""show_provenance.py — 显示三稿更正后的数据来源段落"""
import io, os, re

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(D, "archive", "CJTER_Chinese")

te = io.open(os.path.join(D, "main.tex"), encoding="utf-8").read()
i = te.find("We must also record two data-provenance")
j = te.find("\\subsection", i)
if j < 0:
    j = i + 4000
print("=" * 100)
print("英文 main.tex — 更正后的数据来源披露")
print("=" * 100)
print(re.sub(r"\s+", " ", te[i:j]).strip())

for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    t = io.open(os.path.join(ZH, fn), encoding="utf-8").read()
    k = t.find("我们还必须记录两项数据来源")
    m = t.find("\\subsection", k)
    if m < 0 or m - k > 4000:
        m = k + 2200
    print()
    print("=" * 100)
    print("%s — 更正后的数据来源披露" % fn)
    print("=" * 100)
    print(re.sub(r"\s+", " ", t[k:m]).strip()[:2400])
