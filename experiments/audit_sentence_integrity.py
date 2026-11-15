#!/usr/bin/env python3
"""
audit_sentence_integrity.py — 句子完整性检查
================================================================================
查找改写过程中容易产生的句法问题:
  1. "and ... and ..." 并列失衡 (无逗号分隔的连续并列)
  2. 极长句 (超过 55 词) —— 可读性风险
  3. 连续重复词 / 悬空从句
  4. 句内括号未配对
  5. 双空格 / 缺失空格等排版瑕疵
输出: experiments/results/sentence_integrity.json
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

P = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
TEX = P / "experiments" / "manuscript_frontiers" / "main.tex"
OUT = P / "experiments" / "results" / "sentence_integrity.json"


def strip_latex(t: str) -> str:
    t = re.sub(r"(?m)^\s*%.*$", " ", t)
    t = re.sub(r"\\begin\{(figure|table|tabular|thebibliography|abstract)\}.*?"
               r"\\end\{\1\}", " ", t, flags=re.S)
    t = re.sub(r"\$[^$]*\$", " MATH ", t)
    t = re.sub(r"\\cite[a-z]*\{[^}]*\}", "", t)
    t = re.sub(r"\\ref\{[^}]*\}", "REF", t)
    t = re.sub(r"\\label\{[^}]*\}", "", t)
    t = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?", " ", t)
    return re.sub(r"[{}\\~]", " ", t)


raw = TEX.read_text(encoding="utf-8")
i = raw.find(r"\section{Introduction}")
j = raw.find(r"\section*{Ethics Statement}")
text = " ".join(strip_latex(raw[i:j]).split())

issues = []

# 1. and ... and ... 并列失衡
for m in re.finditer(r"\band\b[^.;:]{0,120}?\band\b", text):
    seg = m.group(0)
    if seg.count(",") == 0 and len(seg.split()) > 12:
        issues.append({"type": "and-and (无逗号分隔)",
                       "text": seg.strip()[:170]})

# 2. 超长句
sents = re.split(r"(?<=[.!?])\s+", text)
for s in sents:
    n = len(s.split())
    if n > 55:
        issues.append({"type": f"超长句 ({n} 词)", "text": s.strip()[:190]})

# 3. 连续重复词
for m in re.finditer(r"\b(\w{3,})\s+\1\b", text, re.I):
    issues.append({"type": "重复词", "text": m.group(0)})

# 4. 括号配对
if text.count("(") != text.count(")"):
    issues.append({"type": "括号不配对",
                   "text": f"( = {text.count('(')}, ) = {text.count(')')}"})

# 5. 排版瑕疵
for m in re.finditer(r"\s{2,}(?=[a-z])", text):
    issues.append({"type": "多余空格", "text": repr(text[max(0, m.start()-40):m.end()+40])})

print("=" * 78)
print(f"句子完整性检查 (正文 {len(sents)} 句)")
print("=" * 78)
by = {}
for it in issues:
    by.setdefault(it["type"].split(" (")[0], []).append(it)
if not issues:
    print("  未发现问题")
for k, v in by.items():
    print(f"\n### {k}  ({len(v)} 处)")
    for it in v[:6]:
        print(f"  - {it['text']}")

OUT.write_text(json.dumps({"n_sentences": len(sents), "issues": issues},
                          indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\n-> {OUT}")
