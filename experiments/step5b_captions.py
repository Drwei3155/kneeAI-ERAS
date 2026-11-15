#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step5b_captions.py — 修正剩余 3 个图注 (改用不跨行锚点)
================================================================================
前次失败原因: 源文本在 ~100 字符处硬换行, 长串匹配失败。
做法: 分句替换, 每处用不含换行的短句作锚点。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()
def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
before = wc(t)

# 逐句替换 (锚点均不跨行)
SENT = [
# 图注1: 分句压缩
("\\caption{Overview of the BiomechEngine four-stage pipeline for knee joint moment estimation from kinematic input.",
 "\\caption{The BiomechEngine four-stage pipeline."),
("\\textit{Stage 1} (Kinematic Processing): raw joint angle trajectories are smoothed using Savitzky-Golay filtering followed by Kalman filtering; angle conventions are normalised to a consistent reference frame.",
 "\\textit{Stage 1}: Savitzky-Golay and Kalman smoothing with angle-convention normalisation."),
("\\textit{Stage 2} (Musculoskeletal Modeling): a Hill-type muscle--tendon model (Rajagopal et al., 2016; Zajac, 1989) estimates knee joint moments from joint angles and segment inertial properties without EMG or force plate input.",
 "\\textit{Stage 2}: a Hill-type muscle--tendon model estimating knee moments from joint angles and segment inertial properties, without EMG or force-plate input."),
("\\textit{Stage 3} (Subject-Specific GBM Residual Correction): a gradient boosting machine regressor trained on AB06 splits~2--4 corrects systematic residuals between the physical model and inverse dynamics reference.",
 "\\textit{Stage 3}: a gradient boosting machine residual correction trained on AB06 splits~2--4."),
("This correction is subject-specific and does not generalise without retraining.",
 "It is subject-specific and does not generalise without retraining."),
("\\textit{Stage 4} (Strength Index Derivation): corrected moments are normalised to body mass and mapped to a 0--100 composite strength index referenced against population normative data.}",
 "\\textit{Stage 4}: mass-normalised moments mapped to a 0--100 composite strength index referenced against population norms.}"),

# 图注3: 压缩机制句
("The GBM-corrected model tracks the reference waveform in time while underestimating peak amplitude by 26.4\\%; neither the timing nor the amplitude of the reference waveform is reproduced, which is quantified in Section~\\ref{sec:tier2res}.",
 "Peak amplitude is underestimated by 26.4\\%, and neither the timing nor the amplitude of the reference waveform is reproduced."),
("\\textbf{(B)} worst-performing trial, which illustrates the mechanism underlying the amplitude compression reported in Section~\\ref{sec:tier2res}: the uncorrected physical model (gray) reaches its maximum at a phase of the gait cycle at which the reference moment is near its minimum, i.e.\\ the error is one of phase as well as of amplitude, and the GBM-corrected output (blue) is contracted into a narrow band around the trial mean rather than reproducing the trial-specific loading pattern.}",
 "\\textbf{(B)} worst-performing trial, illustrating the compression mechanism: the uncorrected model (gray) peaks at a gait phase where the reference is near its minimum, so the error is one of phase as well as amplitude, while the corrected output (blue) contracts into a narrow band around the trial mean.}"),

# 图注6: 压缩
("The wide limits of agreement reflect frame-level amplitude variability from unmodelled antagonist co-contraction in EMG-free Hill-type models, not a systematic directional bias.",
 "The wide limits reflect frame-level amplitude variability rather than a systematic directional bias."),
("Note the narrow spread of the point cloud along the $x$-axis (mean knee moment): the estimated moment occupies a restricted range regardless of the reference magnitude, which is the direct signature of the amplitude compression discussed in Section~\\ref{sec:paradox}.}",
 "The narrow spread of the point cloud along the $x$-axis is the signature of the amplitude compression discussed in Section~\\ref{sec:paradox}.}"),
]

ok = miss = 0
for old, new in SENT:
    if old in t:
        t = t.replace(old, new, 1); ok += 1
    else:
        miss += 1; print("  [未命中] %s" % old[:78])
io.open(P, "w", encoding="utf-8", newline="").write(t)
after = wc(t)
print("命中 %d/%d ; 全文 %d -> %d 词 (本轮省 %d)" % (ok, len(SENT), before, after, before - after))
print("距 12,000 目标尚需减少: %d 词" % max(0, after - 12000))
sys.exit(1 if miss else 0)
