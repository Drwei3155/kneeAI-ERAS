# -*- coding: utf-8 -*-
"""
修正两处标签错误（不改任何数值）。

依据：final_analysis.json 中 "pearson_r_mean" = 0.2264，说明 0.226 是
逐 trial r 的均值；真·池化帧级 r 经 evaluate_all_subjects.py 复现为
0.0845（未校正）/ 0.1358（校正后），与 ablation_engine_features.py:293
标注的"论文 pooled r 0.1358"一致。

同理 53.22 / 26.78 是"逐 trial RMSE 的均值"，而 51.57 / 24.53 才是 pooled。
"""
import shutil
from pathlib import Path

m = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
shutil.copy2(m, m.with_suffix(".tex.bak_before_pooled_label_fix"))
t = m.read_text(encoding="utf-8")

EDITS = [
    # (1) Table 2: the r row is a per-trial mean, not a pooled frame-level r
    ("Pearson $r$, pooled frame level & 0.081 & $-$0.049 & 0.283 & 0.226 \\\\",
     "Pearson $r$, mean of per-trial & 0.081 & $-$0.049 & 0.283 & 0.226 \\\\",
     "Table 2: r row label"),

    # (2) section 4.2 prose: 53.22/26.78 are per-trial means, not pooled
    ("pooled RMSE fell from 53.22 to 26.78~N$\\cdot$m while the frame-level "
     "Pearson~$r$ also fell, from 0.283 to 0.226,",
     "mean per-trial RMSE fell from 53.22 to 26.78~N$\\cdot$m while the mean "
     "per-trial Pearson~$r$ also fell, from 0.283 to 0.226,",
     "section 4.2: pooled -> mean per-trial"),
]

print("=" * 90)
print("LABEL FIXES (no numeric values changed)")
print("=" * 90)
for old, new, label in EDITS:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-38s found %d" % (label, n))
        continue
    t = t.replace(old, new)
    print("  [ OK ] %s" % label)

m.write_text(t, encoding="utf-8")
print("-" * 90)
print("written:", m)
