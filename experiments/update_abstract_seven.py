# -*- coding: utf-8 -*-
"""
第 4 步：摘要与结论反映七例证据。用替换而非纯新增，控制字数。

数字来源：
  * 七例 = AB06, AB07, AB09--AB13（3 女 4 男，55--86.2 kg）
  * 转移测试总 trial = 95 (AB07) + 498 (AB09--AB13) = 593
  * 常数预测器在 6/7 例胜过校正输出；两参数仿射在 6/7 例胜过校正输出
"""
import shutil
from pathlib import Path

M = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
shutil.copy2(M, M.with_suffix(".tex.bak_before_abstract_seven"))
m = M.read_text(encoding="utf-8")

E = [
 # --- 摘要 Methods：两例 -> 七例（更短）
 ("Reference data came from two AddBiomechanics subjects, AB06 (male, 74.8~kg, 1.80~m) and "
  "AB07 (female, 55~kg, 1.65~m).",
  "Reference data came from seven AddBiomechanics subjects (AB06, AB07, AB09--AB13; three "
  "female, four male; 55--86~kg).",
  "摘要 Methods：两例 -> 七例"),

 # --- 摘要 Methods：转移测试对象
 ("transfer applied it unchanged to AB07 (95 trials)",
  "transfer applied it unchanged to the other six subjects (593 trials)",
  "摘要 Methods：转移对象"),

 # --- 摘要 Results：补七例核心发现
 ("and correction merely reversed the peak-moment error from +87\\% to $-$26.4\\%.",
  "and correction merely reversed the peak-moment error from +87\\% to $-$26.4\\%. Across the "
  "seven subjects, a constant predictor outperformed the corrected output in six and a "
  "two-parameter affine fit in six.",
  "摘要 Results：七例发现"),

 # --- 结论：both subjects -> all subjects tested，并补复现结论
 ("within-trial agreement was poor in both subjects, and residual correction compressed dynamic "
  "range rather than restoring waveform agreement.",
  "within-trial agreement was poor in all subjects tested, residual correction compressed dynamic "
  "range rather than restoring waveform agreement, and the pattern replicated across seven "
  "subjects: correction lowered pooled RMSE in all seven, yet was outperformed by a constant "
  "predictor in six.",
  "结论：七例复现"),
]

print("=" * 90)
print("ABSTRACT / CONCLUSION UPDATE (seven-subject evidence)")
print("=" * 90)
tot = 0
for old, new, lab in E:
    n = m.count(old)
    if n != 1:
        print("  [SKIP] %-30s found %d" % (lab, n))
        continue
    d = len(new.split()) - len(old.split())
    tot += d
    m = m.replace(old, new)
    print("  [ OK ] %-30s %+4d words" % (lab, d))

M.write_text(m, encoding="utf-8")
print("-" * 90)
print("  net %+d words" % tot)
