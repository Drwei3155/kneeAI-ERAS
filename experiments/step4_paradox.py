#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step4_paradox.py — 步骤4: Statistical Paradox 减压 (1708 -> ~850 词)
================================================================================
删除的重复:
  * "The compression is a rescaling, not classical regression to the mean" 出现 2 次
  * "GRF 归因仍属假设" 在讨论与本小节各说一次 -> 只留局限节
  * 池化 RMSE 误导性在消融结果与本小节重复 -> 本小节只留结论
保留: 机制链完整 (悖论 -> GRF 载荷 -> 固定缩放 -> 解释三项观察 -> 不可迁移原因)
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

i = t.find("\\subsection{Statistical Paradox and Operational Boundaries}")
j = t.find("\\subsection{Proposed Future Clinical Integration Pathway}")
if i < 0 or j < 0:
    print("[FAIL] 小节边界未找到"); sys.exit(1)
OLD_W = len(re.findall(r"[A-Za-z][A-Za-z\-']+", t[i:j]))

NEW = r"""\subsection{Statistical Paradox and Operational Boundaries}
\label{sec:paradox}

A central feature of the Tier~2 results is that the GBM correction improved average error without improving agreement: pooled RMSE fell from 53.22 to 26.78~N$\cdot$m while the frame-level Pearson~$r$ also fell, from 0.283 to 0.226, and within-trial ICC(2,1) remained poor (0.144). The three observations are mechanistically linked, and the link is what defines the operating boundary of this tool.

The physical pathway receives a load input whose timing is unrelated to the subject's gait cycle. The pooled correlation between the pipeline's estimated and the measured vertical ground reaction force is near zero ($r$ = 0.016; Section~\ref{sec:grfresults}), and because that comparison involves no search over relative timing offset and the estimated force is a frame-locked periodic waveform, the value establishes that the approximation is not a reconstruction of the measured loading curve. Since the sagittal-plane moment balance requires the GRF moment arm, this input determines the amplitude of the computed moment, and an incorrect one propagates directly into it.

The ablation shows what the learned correction does when faced with that underdetermined input: it applies a fixed global rescaling of the physical model's output, a factor of approximately 0.079 plus a constant offset of 5.73~N$\cdot$m, and a two-parameter linear form of exactly this kind reproduces all but 0.2\% of the full non-linear model's held-out RMSE. That single mechanism accounts quantitatively for all three observations. It lowers average absolute error, because it removes a systematic amplitude offset. It simultaneously lowers the linear association that Pearson~$r$ measures, because a fixed rescaling compresses the corrected estimates toward a central band regardless of the true instantaneous moment. And it reverses the direction of peak-moment error, from a 87\% overestimation to a 26.4\% underestimation, because the compression scales the largest values most. This is amplitude attenuation by rescaling, not statistical ``regression to the mean'' in the classical sense.

The same mechanism explains why the correction fails to transfer. A rescaling factor is a global property of the subject and recording session on which it was fitted, not a function of the instantaneous gait state, so it carries no information that could adjust to a new individual. A model that had learned a genuinely state-dependent error surface would be expected to transfer at least partially; one that has learned a single scale factor cannot, and empirically it did not (Section~\ref{sec:transfer}).

The ablation also establishes what the pipeline's accuracy is and is not attributable to. The physical backbone is not decorative: removing its two outputs from the correction model's feature set costs 4.61~N$\cdot$m of RMSE (21.0\%), and permuting the physical model's estimated moment raises RMSE by 36.91~N$\cdot$m, roughly 1.6 times the combined contribution of all 13 kinematic descriptors and 7.2 times the strongest single one. The converse, however, is more revealing: an equivalently configured model given only the physical model's outputs, and none of the 13 kinematic descriptors, lands within 4.0\% of the full model's RMSE. Once that output has been rescaled, the learned component contributes little beyond what the physical model already encodes. The physical pathway therefore supplies amplitude scale, while the kinematic descriptors supply some rank information the physical output lacks; a single pooled error statistic cannot distinguish these roles, which is why the bias-corrected reductions reported here should not be read as waveform recovery.

"""

t = t[:i] + NEW + t[j:]
io.open(P, "w", encoding="utf-8", newline="").write(t)
NEW_W = len(re.findall(r"[A-Za-z][A-Za-z\-']+", NEW))
print("Statistical Paradox: %d -> %d 词  (省 %d)" % (OLD_W, NEW_W, OLD_W - NEW_W))
print("  label sec:paradox 保留:", "\\label{sec:paradox}" in NEW)
