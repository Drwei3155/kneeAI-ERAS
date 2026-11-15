# -*- coding: utf-8 -*-
"""
用重写后的噪声分析结果替换论文中的旧数字。

旧数字来源：sensitivity_noise.py（独立实现，有两个参数 bug + 漏传 hip/ankle 特征）
新数字来源：noise_on_main_pipeline.py（复用 run_final_analysis 的 process_one_trial，
           σ=0 逐位复现主分析 26.778559 / 24.533082，97 trials / 49,002 frames）

| σ | 逐 trial 均值 ± SD | pooled | Δtrial |
|---|---|---|---|
| 0 | 26.78 ± 7.38 | 24.53 | —      |
| 1 | 27.75 ± 7.08 | 25.53 | +3.61% |
| 2 | 30.29 ± 6.81 | 28.54 | +13.11%|
| 5 | 39.58 ± 7.56 | 39.92 | +47.79%|
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN, SUP = MF / "main.tex", MF / "supplementary" / "supplementary.tex"

# ---------------------------------------------------------------- main text
m = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MAIN.with_suffix(".tex.bak_before_noise_update"))

OLD_MAIN = ("Adding controlled Gaussian noise to the input knee angle across all 97 evaluation "
            "trials produced essentially no degradation at $\\sigma = 1^{\\circ}$ ($-$0.4\\%), "
            "+3.2\\% at $\\sigma = 2^{\\circ}$, and +27.5\\% at $\\sigma = 5^{\\circ}$ "
            "(40.11~N$\\cdot$m), which remains below the uncorrected physical model baseline of "
            "53.22~N$\\cdot$m.")
NEW_MAIN = ("Adding controlled Gaussian noise to the input knee angle across all 97 evaluation "
            "trials, and re-running the pipeline through the same code path as the primary "
            "analysis, produced a rise of 3.6\\% at $\\sigma = 1^{\\circ}$, 13.1\\% at "
            "$\\sigma = 2^{\\circ}$, and 47.8\\% at $\\sigma = 5^{\\circ}$ (39.58~N$\\cdot$m), "
            "which remains below the uncorrected physical model baseline of 53.22~N$\\cdot$m.")

print("=" * 92)
print("MAIN TEXT")
print("=" * 92)
print("  anchor count:", m.count(OLD_MAIN))
if m.count(OLD_MAIN) == 1:
    m = m.replace(OLD_MAIN, NEW_MAIN, 1)
    MAIN.write_text(m, encoding="utf-8")
    print("  [ OK ] noise sentence updated (%+d words)" % (len(NEW_MAIN.split()) - len(OLD_MAIN.split())))

# ---------------------------------------------------------------- S7
s = SUP.read_text(encoding="utf-8")
shutil.copy2(SUP, SUP.with_suffix(".tex.bak_before_noise_update"))

OLD_S7_START = "The noise-sensitivity analysis adds controlled Gaussian noise"
i = s.find(OLD_S7_START)
j = s.find("\\section*{S8.", i)
print("\n" + "=" * 92)
print("SUPPLEMENTARY S7")
print("=" * 92)
if i > 0 and j > i:
    NEW_S7 = r"""The noise-sensitivity analysis adds controlled Gaussian noise
($\sigma$~=~1$^{\circ}$, 2$^{\circ}$, 5$^{\circ}$) to the input knee-angle time series of all 97
evaluation trials and re-runs the pipeline through the same code path as the primary analysis
(\texttt{experiments/noise\_on\_main\_pipeline.py}, which imports \texttt{process\_one\_trial} from
\texttt{run\_final\_analysis.py} rather than reimplementing the estimator). The
$\sigma$~=~0$^{\circ}$ condition therefore reproduces the primary result exactly: 26.78~$\pm$~7.38
N$\cdot$m as the mean of per-trial RMSE and 24.53~N$\cdot$m pooled over 49,002 frames, with the 97
per-trial values identical to those reported in the main text. Noise was applied to the
knee-angle column only, with all other columns preserved byte-for-byte so that no rounding
change could cross a split threshold in the correction model; within a trial the same unit noise
realisation was used at every $\sigma$, so that the $\sigma$~=~1$^{\circ}$ perturbation is
contained in the $\sigma$~=~5$^{\circ}$ one.

Rmse rose to 27.75~$\pm$~7.08 N$\cdot$m at $\sigma$~=~1$^{\circ}$ (+3.6\% relative to
$\sigma$~=~0$^{\circ}$), 30.29~$\pm$~6.81 N$\cdot$m at $\sigma$~=~2$^{\circ}$ (+13.1\%), and
39.58~$\pm$~7.56 N$\cdot$m at $\sigma$~=~5$^{\circ}$ (+47.8\%; 39.92~N$\cdot$m pooled), which
remains below the uncorrected physical model baseline of 53.22~N$\cdot$m. Degradation is
therefore gradual rather than catastrophic across this range, consistent with the
Savitzky--Golay filter (window 11 frames, $\approx$55~ms) suppressing high-frequency
perturbation, but it is not negligible: half of the pipeline's total error at
$\sigma$~=~0$^{\circ}$ is recovered as degradation by $\sigma$~=~5$^{\circ}$. The analysis adds
noise to the knee angle alone and does not characterise the effect of simultaneous error in the
hip and ankle angles, which enter the correction model as separate features and would be
expected to degrade performance further.

"""
    s = s[:i] + NEW_S7 + s[j:]
    SUP.write_text(s, encoding="utf-8")
    print("  [ OK ] S7 rewritten")
else:
    print("  [SKIP] S7 block not located (i=%d j=%d)" % (i, j))

print("\ndone")
