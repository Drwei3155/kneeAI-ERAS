# -*- coding: utf-8 -*-
"""
第 2 步：披露 BiomechEngine 的校正截断，厘清两组 RMSE 分属不同配置。

事实（已由 evaluate_all_subjects.py / verify_affine_02pct.py 复现）：
  * 消融口径（无截断）：训练帧拟合的 2 参数仿射 22.00 N·m vs 同子集重训的
    15 特征 GBM 21.96 N·m → 差 0.172%（论文的 "0.2%"）。
  * 引擎口径（已发布模型推理，校正被 clip 在 −93.5 N·m = 半最大腘绳肌力矩）：
    AB06 有 7.28% 帧饱和，pooled RMSE 24.53 N·m；未截断重建仅 21.91 N·m。
  * 因此 21.96 与 24.53 之间约 2.6 N·m 的差来自截断，不是模型差异。

不改动任何数值，只补一句说明，使读者不会把 22.00 与 26.78 当成同一口径。
"""
import shutil
from pathlib import Path

m = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
shutil.copy2(m, m.with_suffix(".tex.bak_before_truncation_disclosure"))
t = m.read_text(encoding="utf-8")

OLD = ("The full gradient-boosted model with 15 features and 200 boosting iterations "
       "achieved 21.96~N$\\cdot$m, better by only 0.04~N$\\cdot$m (0.2\\%).")
NEW = ("The full gradient-boosted model with 15 features and 200 boosting iterations "
       "achieved 21.96~N$\\cdot$m, better by only 0.04~N$\\cdot$m (0.2\\%). "
       "Both ablation values are unbounded; when the correction is applied through "
       "BiomechEngine it is clipped at $-$93.5~N$\\cdot$m (the half-maximal hamstring "
       "moment), which saturates 7.3\\% of AB06 frames and raises pooled frame-level RMSE "
       "from 21.91 to 24.53~N$\\cdot$m. The ablation figures (22.00 and 21.96~N$\\cdot$m) "
       "and the engine figures (26.78 and 24.53~N$\\cdot$m) therefore describe different "
       "configurations of the same model.")

n = t.count(OLD)
print("anchor found:", n)
if n == 1:
    t = t.replace(OLD, NEW)
    m.write_text(t, encoding="utf-8")
    print("  [ OK ] truncation disclosure inserted")
    print("  added words:", len(NEW.split()) - len(OLD.split()))
else:
    print("  [SKIP] anchor count != 1")
