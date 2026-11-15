# -*- coding: utf-8 -*-
"""
数值全量口径核查。

方法：对每个关键数字，找出正文中每一处出现，取其上下文，判断该处把它
描述成 pooled（池化帧级）还是 per-trial（逐 trial 均值），与它的真实口
径比对，报告矛盾。

真实口径（已由 evaluate_all_subjects.py 独立验证）：
  pooled   : 51.57 / 24.53 (AB06), 31.57 / 17.80 (AB07), 0.085 / 0.136 (AB06 r),
             0.093 / 0.082 (AB07 r), 22.00 / 21.96 (消融), 21.75 (常数预测器)
  pertrial : 53.22 / 26.78 (AB06), 30.91 / 19.51 (AB07), 0.283 / 0.226 (AB06 r),
             0.081 / -0.049 (AB07 r)
"""
import re
from pathlib import Path

MAIN = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
text = MAIN.read_text(encoding="utf-8")
flat = re.sub(r"\s+", " ", text)

POOLED = ["51.57", "24.53", "31.57", "17.80", "22.00", "21.96", "21.75"]
PERTRIAL = ["53.22", "26.78", "30.91", "19.51", "0.283", "0.226"]

POOL_RE = re.compile(r"pooled|pool", re.I)
PER_RE = re.compile(r"per-trial|per trial|逐\s*trial|逐试次", re.I)

rows = []
for num, expect in [(n, "pooled") for n in POOLED] + [(n, "pertrial") for n in PERTRIAL]:
    for m in re.finditer(re.escape(num), flat):
        a, b = max(0, m.start() - 110), min(len(flat), m.end() + 110)
        ctx = flat[a:b]
        # 只看同一句内的线索
        pool_hit = bool(POOL_RE.search(ctx))
        per_hit = bool(PER_RE.search(ctx))
        if pool_hit and not per_hit:
            label = "pooled"
        elif per_hit and not pool_hit:
            label = "pertrial"
        elif pool_hit and per_hit:
            label = "both"
        else:
            label = "none"
        bad = (label not in (expect, "both", "none"))
        rows.append((num, expect, label, bad, ctx.strip()))

bad = [r for r in rows if r[3]]
print("=" * 100)
print("数值口径核查：共 %d 处出现" % len(rows))
print("=" * 100)
print("\n【矛盾】数字被描述成与实际相反的口径：%d 处\n" % len(bad))
for num, expect, label, _, ctx in bad:
    print("  %-8s 实际=%-9s 文中=%-9s" % (num, expect, label))
    print("     …%s…\n" % ctx)

none_ = [r for r in rows if r[2] == "none"]
print("-" * 100)
print("【无明确口径词】需人工判读：%d 处\n" % len(none_))
for num, expect, label, _, ctx in none_[:14]:
    print("  %-8s 实际=%-9s …%s…" % (num, expect, ctx[:150]))
