#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""inventory_cites.py — 清点两个中文稿中的"作者 年份"叙事引用与已有 \\cite"""
import io, os, re

CN = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"

for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    t = io.open(os.path.join(CN, fn), encoding="utf-8").read()
    print("=" * 92)
    print(fn)
    print("=" * 92)
    # 去掉已有的 \cite{...}，避免重复计数
    t2 = re.sub(r"\\cite[a-z]*\{[^}]*\}", "\u0001", t)
    # 作者姓 + 可选 et al + 年份
    pat = re.compile(r"([A-Z][A-Za-z\u00C0-\u024F\-']+)(?:\s*(?:et~al\.?|等))?[~\s]*(\d{4}[a-z]?)")
    hits = []
    for m in pat.finditer(t2):
        # 排除明显的非引用（如 AB06, Hill-type 后跟数字等）
        name, yr = m.group(1), m.group(2)
        if name in ("AB06", "AB07", "Tier", "RMSE", "ICC", "GBM", "EMG", "GRF", "OpenSim",
                    "BiomechEngine", "AddBiomechanics", "Hill", "Python", "NumPy", "SciPy",
                    "Savitzky", "Kalman", "Bland", "Altman", "LoA", "P", "Z", "BMI", "H",
                    "Q", "TKA", "ACLR", "IK", "ID", "LSI", "CI", "SD", "MAE", "BM", "SI"):
            continue
        hits.append((name, yr, m.start()))
    from collections import Counter
    c = Counter((h[0], h[1]) for h in hits)
    print("叙事引用候选 (作者, 年份) -> 次数:")
    for (n, y), k in sorted(c.items()):
        print("   %-24s %-6s x%d" % (n, y, k))
    print("  合计 %d 处, %d 个不同 (作者,年份) 组合" % (len(hits), len(c)))
    print("  已有 \\cite 调用: %d" % len(re.findall(r"\\cite[a-z]*\{", t)))
    print()
