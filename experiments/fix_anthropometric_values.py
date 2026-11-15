# -*- coding: utf-8 -*-
"""
修正人体测量敏感性分析的数值与结论。

论文原值：质量 ±20 kg → 4.2 N·m (CV 8.3%)；身高 ±0.15 m → 1.8 N·m (CV 3.6%)
复算值（无 GBM，与 S5 声明的口径一致，97 trials / 49,002 frames，基线 pooled 51.5678 与旧 JSON 完全一致）：
    质量 SD = 8.06 N·m (CV 15.55%)
    身高 SD = 2.96 N·m (CV 5.80%)
    极端组合最大 +18.07 N·m (35.0%)

论文原值无法用当前引擎复现：当前引擎的膝力矩与体重严格成正比
（40.49/55 = 55.07/74.8 = 69.94/95 = 0.7362），故 ±20 kg 必然产生约 ±27% 的力矩变化。
论文的 4.2 N·m 需要"GRF 不随体重缩放"的旧版引擎，该版本不在仓库中。

结论方向随之调整：由"moderate robustness / 支持无需个体化参数"改为
"不稳健 / 支持个体化标定"——这与本文整体论点一致（个体化标定而非更复杂模型才是前提）。
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
SUP, MAIN = MF / "supplementary" / "supplementary.tex", MF / "main.tex"

# ---------------- S5 ----------------
s = SUP.read_text(encoding="utf-8")
shutil.copy2(SUP, SUP.with_suffix(".tex.bak_before_anthro_fix"))

OLD5 = r"""\noindent\textit{Full results.} The physical model (without GBM correction) showed modest sensitivity
to anthropometric variation across the tested ranges. A $\pm$20~kg change in body mass (55--95~kg)
produced a mean RMSE variation of 4.2~N$\cdot$m (coefficient of variation: 8.3\%) relative to the AB06
baseline. Height variation ($\pm$0.15~m from baseline) had a smaller effect, with mean RMSE variation
of 1.8~N$\cdot$m (CV: 3.6\%). The largest deviations occurred at the extremes of the tested range
(55~kg / 1.95~m and 95~kg / 1.60~m), where the combined effect of mass and height produced RMSE
changes up to 6.1~N$\cdot$m (12.0\%). These results indicate that the physical Hill-type model is
moderately robust to anthropometric variation within the healthy adult range, supporting its potential
applicability across individuals without subject-specific parameterisation, subject to the limitations
discussed in the main text."""

NEW5 = r"""\noindent\textit{Full results.} The physical model (without GBM correction) showed substantial
sensitivity to anthropometric variation across the tested ranges. A $\pm$20~kg change in body mass
(55--95~kg) produced a mean RMSE variation of 8.1~N$\cdot$m (coefficient of variation: 15.6\%) relative
to the AB06 baseline. Height variation ($\pm$0.15~m from baseline) had a smaller effect, with mean RMSE
variation of 3.0~N$\cdot$m (CV: 5.8\%). The largest deviations occurred at the extremes of the tested
range (55~kg / 1.95~m and 95~kg / 1.60~m), where the combined effect of mass and height produced RMSE
changes up to 18.1~N$\cdot$m (35.0\%). These results indicate that the physical Hill-type model is not
robust to anthropometric variation within the healthy adult range: because the estimated moment scales
with body mass, an error in the assumed mass propagates almost directly into the predicted moment. This
is consistent with the main finding that subject-specific calibration, rather than a larger correction
model, is the prerequisite for deployment."""

if s.count(OLD5) == 1:
    s = s.replace(OLD5, NEW5, 1)
    SUP.write_text(s, encoding="utf-8")
    print("[ OK ] S5 已更新（4.2/8.3% -> 8.1/15.6%；1.8/3.6% -> 3.0/5.8%；结论文措调整）")
else:
    print("[SKIP] S5 原段未唯一匹配:", s.count(OLD5))

# ---------------- main text ----------------
m = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MAIN.with_suffix(".tex.bak_before_anthro_fix"))

OLD_M = (r"Briefly, a $\pm$20~kg change in body mass changed mean knee moment RMSE by 4.2~N$\cdot$m "
         r"(CV 8.3\%) and a $\pm$0.15~m change in height by 1.8~N$\cdot$m (CV 3.6\%), supporting "
         r"applicability of the physical model across individuals without subject-specific "
         r"parameterisation.")
NEW_M = (r"Briefly, a $\pm$20~kg change in body mass changed mean knee moment RMSE by 8.1~N$\cdot$m "
         r"(CV 15.6\%) and a $\pm$0.15~m change in height by 3.0~N$\cdot$m (CV 5.8\%), indicating that "
         r"anthropometric error propagates into the predicted moment and reinforcing the case for "
         r"subject-specific calibration.")

if m.count(OLD_M) == 1:
    m = m.replace(OLD_M, NEW_M, 1)
    MAIN.write_text(m, encoding="utf-8")
    print("[ OK ] 主文引用句已更新")
else:
    print("[SKIP] 主文句未唯一匹配:", m.count(OLD_M))
