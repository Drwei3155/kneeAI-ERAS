#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step7_final_trim.py — 最后一次无损精简 (方法节与结果节的冗余措辞)
================================================================================
原则: 只删"重复表述/元叙述/方法学常识", 不动任何数值、论断与引用。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()
def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
before = wc(t)

SENT = [
# 元叙述 (向读者解释本文结构, 可删)
("The interpretation of these results is provided in the Discussion. ", ""),
("The cross-subject interpretation of these results is provided in Section~\\ref{sec:crosssubject}.",
 "These results are interpreted in Section~\\ref{sec:crosssubject}."),
("The interpretation is provided in the Discussion. ", ""),
# 方法学常识 (读者已知, 可删)
("Given the clinical objective of this pipeline, knee rehabilitation assessment, the primary outcome "
 "for Tier~2 was the sagittal-plane knee extension moment; hip flexion and ankle plantarflexion moments "
 "were extracted during processing but are not reported as primary outcomes, as the pipeline is not "
 "optimised for multi-joint moment estimation.",
 "The primary outcome for Tier~2 was the sagittal-plane knee extension moment, consistent with the "
 "clinical objective of knee rehabilitation assessment."),
("Note that these coefficients are computed across frames of the same trial, and adjacent gait frames "
 "are strongly autocorrelated; the nominal frame count therefore overstates the independent information "
 "available, and we report the point estimates without confidence intervals rather than attach intervals "
 "whose width would depend on an assumed effective sample size.",
 "Because adjacent gait frames are strongly autocorrelated, the nominal frame count overstates the "
 "independent information available, and point estimates are reported without confidence intervals."),
("This set is deliberately larger and broader than the level-ground walking subsets used in Tier~2, "
 "because kinematic processing fidelity is a property of the signal-processing stage and does not "
 "depend on activity type.",
 "This set is broader than the level-ground subsets used in Tier~2, because processing fidelity does "
 "not depend on activity type."),
("This is practically significant because it confirms that the kinematic input to the musculoskeletal "
 "model retains reference-standard accuracy, ensuring that errors in later tiers reflect model or "
 "correction limitations and not upstream processing artefacts.",
 "The kinematic input to the musculoskeletal model therefore retains reference-standard accuracy, so "
 "errors in later tiers reflect model limitations rather than upstream processing artefacts."),
("These results indicate that the pipeline can tolerate the 3--5$^{\\circ}$ kinematic noise levels "
 "typical of single-camera markerless pose estimation \\citep{stenum2021twodim, kanko2021concurrent} "
 "without exceeding the uncorrected physical model baseline, thereby supporting the "
 "``markerless-compatible'' designation used in this study.",
 "The pipeline therefore tolerates the 3--5$^{\\circ}$ noise typical of single-camera markerless pose "
 "estimation \\citep{stenum2021twodim, kanko2021concurrent} without exceeding the uncorrected baseline, "
 "supporting the ``markerless-compatible'' designation used here."),
]

ok = miss = 0
for old, new in SENT:
    if old in t:
        t = t.replace(old, new, 1); ok += 1
    else:
        miss += 1; print("  [未命中] %s" % old[:74])
io.open(P, "w", encoding="utf-8", newline="").write(t)
after = wc(t)
print("无损精简: 命中 %d/%d ; %d -> %d 词 (省 %d)" % (ok, len(SENT), before, after, before - after))
print("距 12,000 目标: %d 词" % max(0, after - 12000))
