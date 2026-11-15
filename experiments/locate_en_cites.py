#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""locate_en_cites.py — 列出英文稿每处 \\cite 的上下文与所属小节"""
import io, os, re

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
CN = os.path.join(E, "archive", "CJTER_Chinese")

t = io.open(os.path.join(E, "main.tex"), encoding="utf-8").read()
lines = t.split("\n")

# 记录每行所属 section
cur_sec = ""
sec_of = []
for ln in lines:
    m = re.match(r"\\(section|subsection|subsubsection)\*?\{([^}]*)\}", ln.strip())
    if m:
        cur_sec = m.group(2)
    sec_of.append(cur_sec)

print("### 英文稿 \\cite 位置 (共 %d 处)" % len(re.findall(r"\\cite[a-z]*\{", t)))
n = 0
for i, ln in enumerate(lines):
    for m in re.finditer(r"\\cite[a-z]*\{([^}]*)\}", ln):
        n += 1
        keys = m.group(1)
        a = max(0, m.start() - 55); b = min(len(ln), m.end() + 25)
        print("%3d. L%-4d [%s] %s" % (n, i + 1, sec_of[i][:26], ("..." + ln[a:b] + "...").replace("\n", "")))

print()
print("### 'Li 2016' / 'Li~2016' 出现位置")
for fn in ("main.tex", os.path.join("archive", "CJTER_Chinese", "main_Chinese.tex"),
           os.path.join("archive", "CJTER_Chinese", "main_CJTER.tex")):
    tx = io.open(os.path.join(E, fn), encoding="utf-8").read()
    for m in re.finditer(r"Li[~\s]*2016", tx):
        print("  %-42s ...%s..." % (fn, tx[max(0, m.start()-120):m.start()+90].replace("\n", " ")))
