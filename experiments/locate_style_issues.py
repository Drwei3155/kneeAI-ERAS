#!/usr/bin/env python3
"""locate_style_issues.py — 定位需要改写的具体句子。"""
import io, re, sys
from pathlib import Path

p = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
lines = p.read_text(encoding="utf-8").splitlines()

i0 = next(i for i, l in enumerate(lines) if l.startswith(r"\section{Introduction}"))
i1 = next(i for i, l in enumerate(lines) if l.startswith(r"\section*{Ethics"))

pats = {
    "EM-DASH": r"---",
    "RATHER-THAN": r"\brather than\b",
    "COLON-LIST": r":\s+(The|This|These|It|We|That)\b",
    "IN-ORDER-TO": r"in order to",
    "PASSIVE": r"\b(was|were|is|are|be|been|being)\s+\w+(ed|en)\b",
}

for name, pat in pats.items():
    print("=" * 78)
    print(f"### {name}")
    print("=" * 78)
    n = 0
    for i in range(i0, i1):
        l = lines[i]
        for m in re.finditer(pat, l, re.I):
            a = max(0, m.start() - 130)
            b = min(len(l), m.end() + 130)
            print(f"  L{i+1}: ...{l[a:b]}...")
            n += 1
            if n >= 22:
                break
        if n >= 22:
            break
    print(f"  (显示 {n} 处)")
    print()
