#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_math_cjk.py — 找出并修复数学模式中的 CJK 字符
================================================================================
问题: LaTeX 数学模式 (或 \\mathrm/\\text 之外) 不会渲染 CJK, 例如
      ${}^{[注]}$ 会静默丢掉"注"字 (日志报 Missing character)。
修法: 把 ${}^{[注]}$ 改写为 \\textsuperscript{[\\text{注}]}
      (amsmath 已载入, \\text 可用; \\textsuperscript 在正文中始终可用)。
"""
import io, os, re, sys

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
CJK = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")

total = 0
for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    p = os.path.join(D, fn)
    t = io.open(p, encoding="utf-8", newline="").read()
    body = t.split("\\begin{thebibliography}")[0]
    print("=" * 80)
    print(fn)
    print("=" * 80)

    # 找出所有 $...$ 内联数学段, 报告其中含 CJK 的
    hits = []
    for m in re.finditer(r"\$[^$]*\$", body):
        seg = m.group(0)
        if CJK.search(seg):
            line = body[:m.start()].count("\n") + 1
            hits.append((line, seg))
    if hits:
        for line, seg in hits:
            print("  L%-5d 数学模式含 CJK: %s" % (line, seg))
    else:
        print("  未发现数学模式中的 CJK")

    # 修复: ${}^{[注]} -> \textsuperscript{[\text{注}]}
    n = t.count("${}^{[注]}$")
    if n:
        t = t.replace("${}^{[注]}$", "\\textsuperscript{[\\text{注}]}")
        io.open(p, "w", encoding="utf-8", newline="").write(t)
        print("  已修复 ${}^{[注]}$ -> \\textsuperscript{[\\text{注}]}  x%d" % n)
    total += n
    print()

print("合计修复: %d" % total)
sys.exit(0)
