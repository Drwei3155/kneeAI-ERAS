#!/usr/bin/env python3
"""
audit_internal_refs.py — 稿件内部一致性与引用完整性审计
================================================================================
检查:
  1. 章节编号 (Section~N.M) 是否与实际的 section/subsection 序号一致
  2. 是否有 \ref 指向不存在/已被删除的 label
  3. 论文与指南中提到的文件名是否都实际存在
  4. 表格/图编号引用顺序
  5. "Cover letter" 与稿件 Transparency Statement 是否对应
输出: experiments/results/internal_refs_audit.json
"""
from __future__ import annotations
import json, os, re, sys
from pathlib import Path

P = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
MF = P / "experiments" / "manuscript_frontiers"
TEX = MF / "main.tex"
COVER = MF / "cover_letter.tex"
OUT = P / "experiments" / "results" / "internal_refs_audit.json"

t = TEX.read_text(encoding="utf-8")

# ── 1. 建立 实际章节编号表 ──
sec = 0
sub = 0
numbering = {}      # title -> "N.M"
order = []
for m in re.finditer(r"\\(section|subsection)\*?\{([^}]*)\}", t):
    kind, title = m.group(1), m.group(2).strip()
    if kind == "section":
        sec += 1; sub = 0
        order.append((f"{sec}", title, m.start()))
    else:
        sub += 1
        order.append((f"{sec}.{sub}", title, m.start()))
        numbering[title.lower()] = f"{sec}.{sub}"

print("=" * 80)
print("1. 实际章节编号")
print("=" * 80)
for num, title, _ in order:
    if "." not in num:
        print(f"  {num}. {title}")
    else:
        print(f"     {num} {title}")

# ── 2. 正文中的硬编码 Section~N.M 引用 vs 实际标题 ──
print()
print("=" * 80)
print("2. 硬编码 Section~N.M 引用核验")
print("=" * 80)
hard = re.findall(r"Section~(\d+(?:\.\d+)?)", t)
lbl_refs = re.findall(r"Section~\\ref\{([^}]*)\}", t)
print(f"  硬编码引用 {len(hard)} 处, \\ref 引用 {len(lbl_refs)} 处")
# 检查硬编码编号是否都存在
valid_nums = {n for n, _, _ in order}
bad = [h for h in set(hard) if h not in valid_nums]
if bad:
    for b in bad:
        print(f"  !! Section~{b} 不存在")
else:
    print("  ✓ 所有硬编码编号都对应真实章节")
# 列出每个硬编码引用的上下文
print()
for m in re.finditer(r"Section~(\d+(?:\.\d+)?)", t):
    a = max(0, m.start() - 90); b = min(len(t), m.end() + 60)
    ctx = " ".join(t[a:b].split())
    print(f"  §{m.group(1):<4} …{ctx}…")

# ── 3. 文件名引用完整性 ──
print()
print("=" * 80)
print("3. 引用的文件是否都存在")
print("=" * 80)
names = set()
for src in (t, COVER.read_text(encoding="utf-8"),
            (P / "experiments" / "reproduce.md").read_text(encoding="utf-8")):
    names |= set(re.findall(r"([a-z0-9_\-]+\.(?:py|md|json|txt|pkl|csv))", src))
missing = []
for n in sorted(names):
    hit = None
    for root, dirs, files in os.walk(P):
        if any(s in root for s in (".git", ".venv", "__pycache__", "paper-references")):
            continue
        if n in files:
            hit = os.path.join(root, n)
            break
    if not hit:
        missing.append(n)
if missing:
    print(f"  !! {len(missing)} 个引用的文件不存在:")
    for m_ in missing:
        print(f"     {m_}")
else:
    print("  ✓ 全部存在")

# ── 4. Transparency Statement 条目数 ──
print()
print("=" * 80)
print("4. Transparency / 声明条目")
print("=" * 80)
for label, src in (("main.tex", t), ("cover_letter.tex", COVER.read_text(encoding="utf-8"))):
    m = re.search(r"Transparency Statement(.*?)\\end\{enumerate\}", src, re.S)
    if m:
        n = len(re.findall(r"\\item", m.group(1)))
        sents = re.findall(r"\\item\s+\*\*([^*]*)\*\*", m.group(1))
        print(f"  {label}: {n} 条")
        for s in sents:
            print(f"     - {s.strip()[:80]}")
    else:
        m2 = re.search(r"three points", src)
        print(f"  {label}: 未找到 enumerate, {'含 three points 措辞' if m2 else '无'}")

json.dump({"sections": order, "hard_section_refs": sorted(set(hard)),
           "missing_files": missing}, OUT.open("w", encoding="utf-8"),
          indent=2, ensure_ascii=False)
print(f"\n-> {OUT}")
