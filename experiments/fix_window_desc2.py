#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_window_desc2.py — 修正第二处滤波窗口描述 (措辞不同, 首轮未覆盖)
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")

PAIRS_EN = [
 ("window length adaptively set to min($\\lfloor$fps$/2\\rfloor \\times 2 + 1$,~21) samples, "
  "i.e., 21 samples, approximately 100~ms at the nominal 200~Hz sampling rate)",
  "window length adaptively set to min($\\lfloor$fps$/2\\rfloor \\times 2 + 1$,~11) samples, "
  "i.e., 11 samples, approximately 55~ms at the nominal 200~Hz sampling rate)"),
]
PAIRS_ZH = [
 ("（三阶多项式，21 个样本的窗口长度，对应标称 200~Hz 采样率下约 100~ms）",
  "（三阶多项式，窗口长度自适应取 min($\\lfloor$fps$/2\\rfloor \\times 2 + 1$,~11) 个样本，"
  "对应标称 200~Hz 采样率下 11 个样本、约 55~ms）"),
 ("（三阶多项式，窗口21样本，约100~ms）", "（三阶多项式，窗口长度自适应取min($\\lfloor$fps$/2\\rfloor\\times2+1$,~11)样本，约55~ms）"),
]

TARGETS = [("main.tex", os.path.join(E, "main.tex"), PAIRS_EN),
           ("main_Chinese.tex", os.path.join(ZH, "main_Chinese.tex"), PAIRS_ZH),
           ("main_CJTER.tex", os.path.join(ZH, "main_CJTER.tex"), PAIRS_ZH)]

miss = 0
for name, path, pairs in TARGETS:
    t = io.open(path, encoding="utf-8", newline="").read()
    ok = 0
    for old, new in pairs:
        if old in t:
            t = t.replace(old, new); ok += 1
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    print("%-20s 命中 %d/%d" % (name, ok, len(pairs)))
    if ok < len(pairs):
        miss += len(pairs) - ok

print()
print("=" * 88)
print("残留扫描: 各稿中仍提到 21 样本 / 100 ms 的窗口描述")
print("=" * 88)
PATS = [r"~21\) samples", r"21\s*个样本的窗口", r"窗口\s*21\s*样本",
        r"approximately 100~ms at the nominal", r"约\s*100~ms）"]
for name, path, _ in TARGETS:
    t = io.open(path, encoding="utf-8", newline="").read()
    found = []
    for p in PATS:
        for m in re.finditer(p, t):
            seg = re.sub(r"\s+", " ", t[max(0, m.start()-70):m.end()+50]).strip()
            found.append(seg)
    print("\n  %s: %s" % (name, ("残留 %d 处" % len(found)) if found else "无残留"))
    for s in found:
        print("     ...%s..." % s)

print("\n未命中: %d" % miss)
sys.exit(1 if (miss or any(
    any(re.search(p, io.open(pt, encoding="utf-8").read()) for p in PATS)
    for _, pt, _ in TARGETS)) else 0)
