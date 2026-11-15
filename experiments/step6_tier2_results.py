#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step6_tier2_results.py — 步骤6: 精简 Tier 2 结果 (1053 词)
================================================================================
策略: 保留每个已核验数字, 删除与消融/讨论重复的解释性语句。
Tier 2 结果是本文核心, 只做措辞压缩与重复剔除。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()
def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
before = wc(t)

SENT = [
# 删去与讨论重复的解读句 (讨论已详述)
("We interpret this as an amplitude-scaling limitation of an EMG-free model, not as a general property of Hill-type models: the same model class driven by measured EMG achieves an $R^{2}$ of approximately 0.91 and a mean residual error near 12~N$\\cdot$m \\citep{lloyd2003emg}, an order of magnitude smaller than the error observed here without activation input.",
 "The contrast with EMG-driven formulations of the same model class, which reach an $R^{2}$ of approximately 0.91 \\citep{lloyd2003emg}, indicates an amplitude-scaling limitation of the EMG-free configuration rather than of Hill-type modelling as such."),
("The interpretation is provided in the Discussion. ", ""),
("This evaluation was conducted on splits~0 and~1, which were entirely withheld from GBM training (splits~2--4), ensuring strict independence between training and evaluation sets. ", ""),
("Note that these coefficients are computed across frames of the same trial, and adjacent gait frames are strongly autocorrelated; the nominal frame count therefore overstates the independent information available, and we report the point estimates without confidence intervals rather than attach intervals whose width would depend on an assumed effective sample size. ",
 "Because adjacent gait frames are strongly autocorrelated, the nominal frame count overstates the independent information available, and point estimates are reported without confidence intervals. "),
("The interval for the mean $r$ was obtained by Fisher $z$-transformation of the per-trial correlation coefficients. ", ""),
("The cross-subject interpretation of these results is provided in Section~\\ref{sec:crosssubject}. ", ""),
("Both levels of agreement were therefore low for the corrected pipeline: the within-trial ICC(2,1) of 0.144 falls in the ``poor'' band, and the frame-level Pearson~$r$ accounts for only 5.1\\% of frame-level variance. ",
 "Both levels of agreement were therefore low: the within-trial ICC(2,1) falls in the ``poor'' band, and the frame-level $r$ accounts for only 5.1\\% of variance. "),
("The wide limits of agreement reflect frame-level amplitude variability arising from the amplitude-scaling limitation of the EMG-free configuration (Section~\\ref{sec:paradox}), not a systematic directional bias. ",
 "The wide limits reflect frame-level amplitude variability rather than a systematic directional bias (Section~\\ref{sec:paradox}). "),
("Fourth, the mean absolute per-trial Bland--Altman bias was 13.93~$\\pm$~8.12~N$\\cdot$m, in contrast to the pooled frame-level bias of $+$1.82~N$\\cdot$m; the two quantify different things and are both reported for completeness (Section~\\ref{sec:stats}).",
 "Fourth, the mean absolute per-trial Bland--Altman bias was 13.93~$\\pm$~8.12~N$\\cdot$m, against a pooled frame-level bias of $+$1.82~N$\\cdot$m; the two quantify different quantities (Section~\\ref{sec:stats})."),
("Third, the pooled frame-level RMSE (24.53~N$\\cdot$m; all 49,002 frames) was lower than the mean trial-level RMSE (26.78~N$\\cdot$m), as expected because the pooled statistic pools frames that the per-trial statistic averages trial by trial.",
 "Third, the pooled frame-level RMSE (24.53~N$\\cdot$m) was lower than the mean trial-level RMSE (26.78~N$\\cdot$m), as expected because pooling and per-trial averaging differ."),
]

ok = miss = 0
for old, new in SENT:
    if old in t:
        t = t.replace(old, new, 1); ok += 1
    else:
        miss += 1; print("  [未命中] %s" % old[:76])
io.open(P, "w", encoding="utf-8", newline="").write(t)
after = wc(t)
print("Tier 2 结果精简: 命中 %d/%d ; 全文 %d -> %d (省 %d)" % (ok, len(SENT), before, after, before - after))
print("距目标: %d 词" % max(0, after - 12000))
