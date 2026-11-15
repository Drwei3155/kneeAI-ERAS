#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_bib_en.py — 解析 main.bbl, 输出结构化条目 JSON + 与 CJTER 文献表比对"""
import io, os, re, json

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
CN = os.path.join(E, "archive", "CJTER_Chinese")

bbl = io.open(os.path.join(E, "main.bbl"), encoding="utf-8").read()

# 切分 \bibitem
parts = re.split(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", bbl)
# parts[0] = 前言; 之后 交替 key, body
entries = {}
order = []
for i in range(1, len(parts), 2):
    k = parts[i].strip()
    body = parts[i + 1]
    # 去掉 \bibAnnoteFile / \newblock / \doi 包装
    body = re.sub(r"\\bibAnnoteFile\{[^}]*\}", "", body)
    body = re.sub(r"\\bibAnnote\{[^}]*\}\{[^}]*\}", "", body)
    body = body.replace("\\newblock", " ")
    body = re.sub(r"\\doi\{([^}]*)\}", r"doi:\1", body)
    body = re.sub(r"\s+", " ", body).strip()
    body = body.rstrip(".").strip()
    entries[k] = body
    order.append(k)

print("main.bbl 解析: %d 条" % len(entries))
json.dump(entries, io.open(os.path.join(E, "..", "results", "en_bib_entries.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ---- 与 CJTER 比对 ----
ct = io.open(os.path.join(CN, "main_CJTER.tex"), encoding="utf-8").read()
cparts = re.split(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", ct)
cjt = {}
for i in range(1, len(cparts), 2):
    k = cparts[i].strip()
    b = cparts[i + 1]
    b = b.split("\\end{thebibliography}")[0]
    b = re.sub(r"\s+", " ", b).strip()
    cjt[k] = b

print("main_CJTER bibitem: %d 条" % len(cjt))
print()
print("=== 键名对照 (CJTER -> English) ===")
# 按首作者姓+年 猜测映射
def sig(s):
    m = re.match(r"([A-Z][A-Za-z\-']+)", s)
    y = re.search(r"\((\d{4})[a-z]?\)", s)
    return (m.group(1).lower() if m else "?"), (y.group(1) if y else "?")

esig = {k: sig(v) for k, v in entries.items()}
for k, v in cjt.items():
    # 去掉中文条目里的 [J] 等
    s = sig(v)
    matches = [ek for ek, ev in esig.items() if ev == s]
    print("  %-22s %-22s -> %s" % (k, "%s %s" % s, matches if matches else "*** 英文表中无对应 ***"))
