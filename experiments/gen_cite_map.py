#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_cite_map.py — 从英文稿提取「引用 → 所在句子」映射, 供中文稿补引用。
输出: experiments/results/en_citation_map.md
"""
import io, re
from pathlib import Path

P = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
en = io.open(P / "experiments/manuscript_frontiers/main.tex", encoding="utf-8").read()
bib = io.open(P / "experiments/manuscript_frontiers/references/library.bib", encoding="utf-8").read()

# 每条 bib 的标题与年份
entries = {}
for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", bib, re.S):
    key, body = m.group(2).strip(), m.group(3)
    t = re.search(r"title\s*=\s*\{(.*?)\}\s*,", body, re.S)
    y = re.search(r"year\s*=\s*\{?(\d{4})", body)
    a = re.search(r"author\s*=\s*\{(.*?)\}\s*,", body, re.S)
    entries[key] = {
        "title": " ".join(t.group(1).split()) if t else "?",
        "year": y.group(1) if y else "?",
        "author": " ".join(a.group(1).split())[:60] if a else "?",
    }

# 正文中每个 cite 所在的句子
i = en.find(r"\section{Introduction}")
j = en.find(r"\section*{Ethics Statement}")
body = en[i:j]
sents = re.split(r"(?<=[.;])\s+", body)

out = ["# 英文稿引用映射（供中文稿补引用）\n"]
used = set()
for s in sents:
    ms = list(re.finditer(r"\\cite[a-z]*\{([^}]*)\}", s))
    if not ms:
        continue
    keys = []
    for m in ms:
        keys += [k.strip() for k in m.group(1).split(",")]
    used.update(keys)
    clean = re.sub(r"\\cite[a-z]*\{[^}]*\}", "[引用]", s)
    clean = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?", "", clean)
    clean = " ".join(clean.split())
    if len(clean) < 30:
        continue
    out.append(f"\n- **{', '.join(keys)}**")
    out.append(f"  - 原文: {clean[:300]}")
    for k in keys:
        e = entries.get(k)
        if e:
            out.append(f"  - `{k}` = {e['author']} ({e['year']}) {e['title'][:90]}")

out.append(f"\n\n## 汇总\n- 正文引用 {len(used)} 个 key")
out.append(f"- library.bib 共 {len(entries)} 条")
out.append(f"- 未被正文引用: {sorted(set(entries) - used)}")

outp = P / "experiments/results/en_citation_map.md"
outp.write_text("\n".join(out), encoding="utf-8")
print(f"  写入 {outp}")
print(f"  正文引用 {len(used)} 个 key; bib {len(entries)} 条")
print(f"  未引用: {sorted(set(entries) - used)}")
print()
print("=== 前 12 个引用点 ===")
for line in out[1:60]:
    print(line)
