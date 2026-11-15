# -*- coding: utf-8 -*-
"""batchA_main_edits.py — Batch A: main.tex 零依赖修复"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()
orig = t

REPS = [
    # 1) GRF 口径对齐 S4（mean per-trial ratio 0.92/0.87 -> 8%/13%）
    ("underestimated the measured peak by approximately 9\\% in AB06 (847.5 versus 934.9~N; mean per-trial peak ratio 0.92) and 14\\% in AB07 (623.2 versus 725.0~N; ratio 0.87)",
     "underestimated the measured peak by approximately 8\\% in AB06 (847.5 versus 934.9~N; mean per-trial peak ratio 0.92) and 13\\% in AB07 (623.2 versus 725.0~N; ratio 0.87)"),

    # 2) 2° 与 ROM 的算术
    ("A 2$^{\\circ}$ limit represents approximately 3--5\\% of the typical sagittal-plane knee ROM",
     "A 2$^{\\circ}$ limit represents approximately 3\\% of the typical sagittal-plane knee ROM"),

    # 3) 0.95 高于 0.4--0.8 的措辞
    ("median trial-peak 71.3~N$\\cdot$m, or 0.95~N$\\cdot$m/kg, at the upper end of the 0.4--0.8~N$\\cdot$m/kg range",
     "median trial-peak 71.3~N$\\cdot$m, or 0.95~N$\\cdot$m/kg, slightly above the 0.4--0.8~N$\\cdot$m/kg range"),

    # 4) 11.5% 口径
    ("lowered held-out pooled RMSE by 11.5\\% relative to the frozen AB06 model (22.54 to 19.99~N$\\cdot$m)",
     "lowered held-out pooled RMSE by 11.5\\% (mean of per-fold relative reductions) relative to the frozen AB06 model (mean pooled RMSE 22.54 to 19.99~N$\\cdot$m)"),

    # 5) 删除帧级 p
    ("The frame-level Pearson correlation was $r = 0.226 \\pm 0.208$ ($p$~$<$~0.001, Figure~\\ref{fig:fig3_scatter}).",
     "The frame-level Pearson correlation was $r = 0.226 \\pm 0.208$ (Figure~\\ref{fig:fig3_scatter}); frame-level $p$-values are not used for inference (see Statistical Analysis)."),

    # 6) AB07 CI 标 trial-level
    ("Pearson~$r$~=~0.081~$\\pm$~0.225 (95\\% CI: $-$0.123 to 0.278, i.e.\\ a confidence interval crossing zero) across 95 trials",
     "Pearson~$r$~=~0.081~$\\pm$~0.225 (trial-level 95\\% CI: $-$0.123 to 0.278, i.e.\\ a confidence interval crossing zero) across 95 trials"),

    # 7) 敏感性分析句（M1）
    ("the remaining 97 trials (49,002 frames total) were retained for independent evaluation.",
     "the remaining 97 trials (49,002 frames total) were retained for independent evaluation. "
     "A sensitivity analysis that removed this peak-moment filter (110 candidate trials) gave pooled RMSE of 52.95~N$\\cdot$m for the physical model and 26.94~N$\\cdot$m for the corrected model (per-trial means 53.72 and 27.52~N$\\cdot$m), so the exclusion does not change the conclusions (Supplementary Section~S3)."),

    # 8) 统计方法补充：自相关/多重性/报告规范
    ("Descriptive statistics are reported as mean $\\pm$ standard deviation unless otherwise noted.",
     "Descriptive statistics are reported as mean $\\pm$ standard deviation unless otherwise noted. "
     "Because frames within a trial are autocorrelated and trials within a subject are not independent, frame-level $p$-values are treated as descriptive and inference is at the trial level; no correction for multiplicity was applied. "
     "This study is reported in accordance with the STROBE recommendations for observational research, and the model development and validation follow the TRIPOD+AI framework."),

    # 9) Fig 2 图注措辞
    ("The axis span ($\\pm$0.5$^{\\circ}$) is the acceptance threshold, within which 99.4\\% of frames lie.",
     "The axis span ($\\pm$0.5$^{\\circ}$) is a descriptive reference band, within which 99.4\\% of frames lie."),

    # 10) Fig 7 面板 B 非正态说明
    ("corresponding to an estimated torque utilisation of 23.5~$\\pm$~8.5\\% of maximum capacity --- consistent with the submaximal nature of level-ground walking.",
     "corresponding to an estimated torque utilisation of 23.5~$\\pm$~8.5\\% of maximum capacity --- consistent with the submaximal nature of level-ground walking. "
     "The index distribution is not normal; the fitted curve is shown only to indicate the mean and SD."),

    # 11) Fig 4 图注去掉 p
    ("Pearson $r$ = 0.226 ($p$~$<$~0.001); per-trial mean RMSE = 26.78~$\\pm$~7.38~N$\\cdot$m",
     "Pearson $r$ = 0.226 (descriptive); per-trial mean RMSE = 26.78~$\\pm$~7.38~N$\\cdot$m"),

    # 12) 摘要 Results 配置说明
    ("The learned correction lowered pooled RMSE to 24.53~N$\\cdot$m but collapsed to a two-parameter rescaling (21.96 versus 22.00~N$\\cdot$m, 0.2\\%) without improving within-trial agreement",
     "The learned correction lowered pooled RMSE to 24.53~N$\\cdot$m as implemented (21.96~N$\\cdot$m unclipped), but a two-parameter rescaling matched it to within 0.2\\% (21.96 versus 22.00~N$\\cdot$m) without improving within-trial agreement"),

    # 13) 摘要 Conclusion oracle
    ("and no better than a constant predictor (21.75~N$\\cdot$m).",
     "and no better than an oracle constant set to the reference mean (21.75~N$\\cdot$m)."),

    # 14) 单倍行距
    ("\\usepackage[onehalfspacing]{setspace}\n", ""),
]

for old, new in REPS:
    c = t.count(old)
    print(c, "|", old[:70].replace("\n", " "))
    assert c == 1, old[:80]
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("main.tex updated; chars before/after:", len(orig), len(t))
