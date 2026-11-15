#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step5_captions.py — 步骤5: 精简冗长图注 (保留全部关键数字与结论)
================================================================================
图注总 1,130 词, 其中最长的 3 个达 145/146/136 词。
目标: 保留每个图注的自足性与关键数字, 删除与正文重复的机制解释。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
before = wc(t)

REPL = [
# 图注1 (管线概览, 146 词) — 删与正文重复的逐阶段解释
("\\caption{Overview of the BiomechEngine four-stage pipeline for knee joint moment estimation from "
 "kinematic input. \\textit{Stage 1} (Kinematic Processing): raw joint angle trajectories are smoothed "
 "using Savitzky-Golay filtering followed by Kalman filtering; angle conventions are normalised to a "
 "consistent reference frame. \\textit{Stage 2} (Musculoskeletal Modeling): a Hill-type muscle--tendon "
 "model (Rajagopal et al., 2016; Zajac, 1989) estimates knee joint moments from joint angles and segment "
 "inertial properties without EMG or force plate input. \\textit{Stage 3} (Subject-Specific GBM Residual "
 "Correction): a gradient boosting machine regressor trained on AB06 splits~2--4 corrects systematic "
 "residuals between the physical model and inverse dynamics reference. This correction is subject-specific "
 "and does not generalise without retraining. \\textit{Stage 4} (Strength Index Derivation): corrected "
 "moments are normalised to body mass and mapped to a 0--100 composite strength index referenced against "
 "population normative data.}",
 "\\caption{The BiomechEngine four-stage pipeline. \\textit{Stage 1}: Savitzky-Golay and Kalman smoothing "
 "with angle-convention normalisation. \\textit{Stage 2}: a Hill-type muscle--tendon model estimating knee "
 "moments from joint angles and segment inertial properties, without EMG or force-plate input. "
 "\\textit{Stage 3}: a gradient boosting machine residual correction trained on AB06 splits~2--4; it is "
 "subject-specific and does not generalise without retraining. \\textit{Stage 4}: mass-normalised moments "
 "mapped to a 0--100 composite strength index referenced against population norms.}"),

# 图注3 (力矩波形, 145 词) — 删重复的机制解释
("The GBM-corrected model tracks the reference waveform in time while underestimating peak amplitude by "
 "26.4\\%; neither the timing nor the amplitude of the reference waveform is reproduced, which is "
 "quantified in Section~\\ref{sec:tier2res}. \\textbf{(A)} best-performing trial. \\textbf{(B)} "
 "worst-performing trial, which illustrates the mechanism underlying the amplitude compression reported in "
 "Section~\\ref{sec:tier2res}: the uncorrected physical model (gray) reaches its maximum at a phase of the "
 "gait cycle at which the reference moment is near its minimum, i.e.\\ the error is one of phase as well as "
 "of amplitude, and the GBM-corrected output (blue) is contracted into a narrow band around the trial mean "
 "rather than reproducing the trial-specific loading pattern.}",
 "Amplitude is underestimated by 26.4\\%, and neither the timing nor the amplitude of the reference "
 "waveform is reproduced. \\textbf{(A)} best-performing trial. \\textbf{(B)} worst-performing trial, "
 "illustrating the compression mechanism: the uncorrected model (gray) peaks at a gait phase where the "
 "reference is near its minimum, so the error is one of phase as well as amplitude, while the corrected "
 "output (blue) is contracted into a narrow band around the trial mean.}"),

# 图注6 (BA, 136 词) — 删重复
("The wide limits of agreement reflect frame-level amplitude variability from unmodelled antagonist "
 "co-contraction in EMG-free Hill-type models, not a systematic directional bias. Note the narrow spread "
 "of the point cloud along the $x$-axis (mean knee moment): the estimated moment occupies a restricted "
 "range regardless of the reference magnitude, which is the direct signature of the amplitude compression "
 "discussed in Section~\\ref{sec:paradox}.}",
 "The wide limits reflect frame-level amplitude variability rather than a systematic directional bias. The "
 "narrow spread of the point cloud along the $x$-axis is the signature of the amplitude compression "
 "discussed in Section~\\ref{sec:paradox}.}"),

# 图注8 (Tier3, 107 词) — 压缩
("Note: maximum-torque estimation coefficients were calibrated so that a reference 70~kg adult maps to the "
 "Liu~2025 population mean; Tier~3 therefore constitutes an internal-consistency and face-validity check "
 "rather than an independent accuracy validation.}",
 "Maximum-torque coefficients were calibrated so that a reference 70~kg adult maps to the Liu~2025 "
 "population mean; Tier~3 is therefore a face-validity check, not an independent accuracy validation.}"),

# 图注10 (cross-trial, 122 词) — 压缩
("The modest between-trial correlations indicate that, while within-trial agreement is poor (ICC(2,1) = "
 "0.144), trial-to-trial moment magnitude ranking is only coarse at the current proof-of-concept stage.}",
 "Between-trial correlations are modest, indicating that trial-to-trial magnitude ranking is only coarse "
 "at this stage.}"),

# 图注4 (scatter, 125 词) — 压缩
("Point density is highest well below the identity line at high reference moments, and the fitted slope is "
 "far from unity (0.091), indicating that the pipeline output varies little with the reference torque on a "
 "frame-by-frame basis. This bidirectionally compressed amplitude output is the direct cause of the low "
 "Pearson~$r$ and the wide Bland--Altman limits of agreement.}",
 "Density is highest well below the identity line at high reference moments and the fitted slope is far "
 "from unity (0.091), the direct cause of the low Pearson~$r$ and wide Bland--Altman limits.}"),
]

ok = miss = 0
for old, new in REPL:
    if old in t:
        t = t.replace(old, new, 1); ok += 1
    else:
        miss += 1; print("  [未命中] %s..." % old[:70])
io.open(P, "w", encoding="utf-8", newline="").write(t)
after = wc(t)
print("图注精简: 命中 %d/%d ; 全文 %d -> %d 词 (省 %d)" % (ok, len(REPL), before, after, before - after))
print("尚需减少: %d 词" % max(0, after - 12000))
sys.exit(1 if miss else 0)
