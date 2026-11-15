# -*- coding: utf-8 -*-
"""text_scan_v5.py — 第二轮文本级扫描：重复句、叠词、双空格、占位残留、摘要数字回查"""
import io
import re
from collections import Counter

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
S = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()
s = io.open(S, encoding="utf-8").read()

print("=" * 70)
print("1. 占位/残留扫描")
for pat in [r"TODO", r"TBD", r"XXX", r"\[X", r"\?\?", r"\[\s*\]", r"\\\\\s*\\\\"]:
    hits = re.findall(pat, t)
    if hits:
        print("  ", pat, len(hits))

print("=" * 70)
print("2. 叠词与双空格")
plain = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?", " ", t)
plain = re.sub(r"[{}$\\]", " ", plain)
for m in re.finditer(r"\b(\w+)\s+\1\b", plain, flags=re.I):
    w = m.group(1).lower()
    if w not in {"that", "had"}:
        print("   叠词:", repr(plain[max(0, m.start() - 40):m.end() + 40]))
ds = [m.start() for m in re.finditer(r"[a-z,;]\s{2,}[A-Za-z]", t)]
print("   双空格候选:", len(ds))
for i in ds[:5]:
    print("     ", repr(t[i - 30:i + 40]))

print("=" * 70)
print("3. 句级重复（>=60 字符，出现 >=2 次）")
sents = [x.strip() for x in re.split(r"(?<=[.!?])\s+", plain) if len(x.strip()) >= 60]
norm = [re.sub(r"\s+", " ", x.lower()) for x in sents]
cnt = Counter(norm)
dups = [(k, v) for k, v in cnt.items() if v >= 2 and not k.startswith(("figure", "table"))]
print("   重复句:", len(dups))
for k, v in dups[:8]:
    print("   x%d %s" % (v, k[:150]))

print("=" * 70)
print("4. 摘要数字是否都在正文出现")
ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, flags=re.S).group(1)
body = t.replace(ab, " ")
nums = sorted(set(re.findall(r"\d+(?:\.\d+)?", ab)), key=lambda x: (len(x), x))
missing = []
for n in nums:
    if len(n) == 4 and n.startswith(("19", "20")):
        continue
    if n in ("1", "2", "3", "4"):
        continue
    if n not in body:
        missing.append(n)
print("   摘要数字:", nums)
print("   正文缺失:", missing)

print("=" * 70)
print("5. 图表引用计数")
for lab in ["fig:", "tab:", "sec:"]:
    print("  ", lab, "refs:", len(re.findall(r"\\ref\{" + lab, t)),
          "labels:", len(re.findall(r"\\label\{" + lab, t)))
print("=" * 70)
print("6. 补充材料编号")
print("   S1-S13:", len(re.findall(r"\\section\*\{S\d+\.", s)))
print("   tables:", s.count(r"\begin{table}"), " equations:", s.count(r"\begin{equation}"))
