# -*- coding: utf-8 -*-
"""
第三处口径修正（AB07 列）。

证据链：
  * 我们的测试给出 AB07（自身人体测量、95 trials、56,297 frames——与论文的
    trial/帧数完全一致）的真·pooled RMSE = 31.57（未校正）/ 17.80（校正后）；
    逐 trial 均值 = 30.91 ± 9.09 / 19.51 ± 4.52。
  * 论文 Table 2 的 "pooled" 行与 "mean of per-trial" 行在 AB07 两列上数值
    完全相同（30.91 / 19.51）——pooled 与均值不可能恰好相等，说明 pooled 行
    填错了，填成了逐 trial 均值。
  * 结论：Table 2 的 AB07 pooled 行应改为 31.57 / 17.80；
    正文 L232 把 30.91→19.51 称为 "Pooled frame-level RMSE" 应改为 "mean per-trial"。

AB06 列（51.57 / 24.53）本来就是对的，不动。
"""
import shutil
from pathlib import Path

m = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
shutil.copy2(m, m.with_suffix(".tex.bak_before_ab07_pooled_fix"))
t = m.read_text(encoding="utf-8")

EDITS = [
    # Table 2, AB07 pooled row: replace the duplicated per-trial means with true pooled values
    ("RMSE, pooled frame level (N$\\cdot$m) & 30.91 & 19.51 & 51.57 & 24.53 \\\\",
     "RMSE, pooled frame level (N$\\cdot$m) & 31.57 & 17.80 & 51.57 & 24.53 \\\\",
     "Table 2: AB07 pooled values"),

    # prose that calls the per-trial means "Pooled frame-level"
    ("Pooled frame-level RMSE improved from 30.91~N$\\cdot$m (uncorrected) to "
     "19.51~N$\\cdot$m (corrected)",
     "Mean per-trial RMSE improved from 30.91~N$\\cdot$m (uncorrected) to "
     "19.51~N$\\cdot$m (corrected)",
     "prose: Pooled frame-level -> mean per-trial"),
]

print("=" * 90)
print("AB07 POOLED-ROW CORRECTION")
print("=" * 90)
for old, new, label in EDITS:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-42s found %d" % (label, n))
        continue
    t = t.replace(old, new)
    print("  [ OK ] %s" % label)

m.write_text(t, encoding="utf-8")
print("-" * 90)
print("done")
