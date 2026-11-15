#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dump_bibs.py — 完整导出 CJTER 26 条与英文 43 条文献"""
import io, os, re, json

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
CN = os.path.join(E, "archive", "CJTER_Chinese")

def parse(path, src):
    t = io.open(path, encoding="utf-8").read()
    parts = re.split(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", t)
    out = {}
    order = []
    for i in range(1, len(parts), 2):
        k = parts[i].strip()
        b = parts[i + 1]
        b = b.split("\\end{thebibliography}")[0]
        b = re.sub(r"\\bibAnnoteFile\{[^}]*\}", "", b)
        b = re.sub(r"\\bibAnnote\{[^}]*\}\{[^}]*\}", "", b)
        b = b.replace("\\newblock", " ")
        b = re.sub(r"\\doi\{([^}]*)\}", r"doi:\1", b)
        b = re.sub(r"\s+", " ", b).strip()
        out[k] = b
        order.append(k)
    return out, order

en, en_order = parse(os.path.join(E, "main.bbl"), "bbl")
cj, cj_order = parse(os.path.join(CN, "main_CJTER.tex"), "cjter")

print("#" * 95)
print("# CJTER 已格式化条目 (%d)" % len(cj))
print("#" * 95)
for i, k in enumerate(cj_order, 1):
    print("%2d. [%s]\n    %s" % (i, k, cj[k]))

print()
print("#" * 95)
print("# 英文 main.bbl 条目 (%d) — doi 已提取" % len(en))
print("#" * 95)
for i, k in enumerate(en_order, 1):
    print("%2d. [%s]\n    %s" % (i, k, en[k]))

json.dump({"en": en, "en_order": en_order, "cjter": cj, "cjter_order": cj_order},
          io.open(os.path.join(E, "..", "results", "bib_all.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n-> 已写入 experiments/results/bib_all.json")
