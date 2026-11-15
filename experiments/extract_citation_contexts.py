#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_citation_contexts.py — 抽取每条参考文献在正文中的引用上下文
================================================================================
输出:
  reference_audit/02_citation_contexts.md  — 人可读
  reference_audit/data/citation_contexts.json — 供后续程序处理
做法:
  * 按句子切分正文 (英文 main.tex, 排除导言区与文献表)
  * 找出每个 \\cite / \\citep / \\citealt 所在句子
  * 同时记录所属小节标题
"""
import io, os, re, json, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit"
os.makedirs(os.path.join(OUT, "data"), exist_ok=True)

t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
body = t[t.find("\\begin{document}"):t.find("\\bibliographystyle")]

# 记录每句所属小节
records = []          # {key, section, sentence}
section = "(front matter)"
for para in re.split(r"\r?\n\r?\n", body):
    m = re.match(r"\s*\\(section|subsection|subsubsection)\*?\{([^}]*)\}", para)
    if m:
        section = m.group(2)
        para = para[m.end():]
    # 按句切分, 保留引用所在的整句
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z\\(])", re.sub(r"\s+", " ", para).strip())
    for s in sents:
        for cm in re.finditer(r"\\cite[a-z]*\{([^}]*)\}", s):
            for k in cm.group(1).split(","):
                k = k.strip()
                if k:
                    records.append(dict(key=k, section=section, sentence=s.strip()))

# 去重 (同一 key 在同一句只留一次)
seen = set(); uniq = []
for r in records:
    sig = (r["key"], r["sentence"][:80])
    if sig in seen:
        continue
    seen.add(sig); uniq.append(r)

# 汇总
KEYS = sorted({r["key"] for r in uniq})
print("正文引用键 %d 个, 引用记录 %d 条" % (len(KEYS), len(uniq)))

# bib 中的全部键 (检查是否有定义未引用)
bib = io.open(os.path.join(E, "references", "library.bib"), encoding="utf-8").read()
DEFINED = re.findall(r"@\w+\{([^,]+),", bib)
print("bib 定义 %d 条" % len(DEFINED))
print("  定义但未引用:", sorted(set(DEFINED) - set(KEYS)) or "无")
print("  引用但未定义:", sorted(set(KEYS) - set(DEFINED)) or "无")

# 写 JSON
json.dump(dict(keys=KEYS, defined=DEFINED, records=uniq),
          io.open(os.path.join(OUT, "data", "citation_contexts.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# 写 markdown
lines = ["# 各参考文献在正文中的引用上下文", "",
         "本文件由 `experiments/extract_citation_contexts.py` 自动生成，", 
         "列出每条被引文献在 `main.tex` 中的**全部引用句原文**及其所属小节。", ""]
for k in KEYS:
    lines.append("## `%s`" % k)
    lines.append("")
    for r in [x for x in uniq if x["key"] == k]:
        lines.append("- **[%s]**" % r["section"])
        lines.append("  > %s" % r["sentence"])
        lines.append("")
io.open(os.path.join(OUT, "02_citation_contexts.md"), "w", encoding="utf-8").write("\n".join(lines))
print("\n-> reference_audit/02_citation_contexts.md")
print("-> reference_audit/data/citation_contexts.json")
