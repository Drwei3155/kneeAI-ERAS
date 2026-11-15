#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step1c_abstract_final.py — 摘要精修到 350 词以内
================================================================================
目标: 正文(Background..Conclusion) <= 350 词
策略: 逐段瘦身; 保留全部已核验数字与机制论断, 删除冗余修饰
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

NEW = r"""\begin{abstract}

\section{}

\textbf{Background:}
Knee muscle strength assessment is central to monitoring recovery after total knee arthroplasty (TKA) and anterior cruciate ligament reconstruction (ACLR), yet gold-standard methods need laboratory equipment unavailable in most clinical settings. Deriving joint moments from kinematics alone is mechanically indeterminate: the sagittal moment balance admits many muscle force distributions, and the two established sources of additional information, measured ground reaction force and measured muscle activation, are both absent in an EMG-free, force-plate-free configuration.

\textbf{Objective:}
To determine whether, and mechanistically why, an EMG-free Hill-type pipeline can estimate knee moments from kinematics alone. We tested whether (1)~kinematic processing preserves input fidelity, (2)~learned residual correction recovers agreement with inverse dynamics, and (3)~that correction transfers to a second subject without retraining.

\textbf{Methods:}
Reference data came from two AddBiomechanics subjects: AB06 (male, 74.8~kg, 1.80~m) and AB07 (female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics without EMG or force-plate data, augmented by a gradient boosting machine residual correction trained on AB06 splits~2--4 and evaluated on held-out splits~0--1 (97 trials). Transfer applied that correction to AB07 unchanged (95 trials). Ablation and permutation importance isolated what the correction computes.

\textbf{Results:}
Kinematic processing preserved input fidelity (knee RMSE~=~0.082$^{\circ}$), and the physical model supplied a measurable share of accuracy (removing its output cost 21.0\% of the RMSE reduction). The learned correction earned almost none of its apparent benefit: it reduced to a single global rescaling of that output, which a two-parameter linear model matched to within 0.2\% (RMSE 22.00 vs.\ 21.96~N$\cdot$m). Corrected-pipeline within-trial agreement stayed poor (ICC(2,1)~=~0.144; $r$~=~0.226), and correction merely reversed the peak-moment error from an 87\% overestimation to a 26.4\% underestimation. Because a fixed rescaling is a property of the subject and session rather than of the gait state, it did not transfer: applied unchanged to AB07 it lowered pooled RMSE from 30.91 to 19.51~N$\cdot$m while driving within-trial ICC(2,1) to $-$0.046 and reversing the sign of $r$. Pooled RMSE is thus unreliable here, a constant predictor carrying no waveform information having scored lower than every fitted model (21.75~N$\cdot$m). Minimal detectable change was 20.4~N$\cdot$m (26.9\% of mean trial-peak moment).

\textbf{Conclusion:}
An EMG-free Hill-type pipeline preserves kinematics and extracts real but bounded value from its physical backbone, yet recovers neither the knee moment waveform nor its amplitude. The failure is mechanistic: the learned correction is a fixed, subject-specific rescaling that cannot adapt to a new individual and that lowers pooled RMSE while destroying waveform information. A minimal detectable change exceeding the 20--40\% deficits reported clinically confines this configuration to population-level screening at most; individual monitoring requires subject-specific load calibration, not a larger correction model.

\tiny
\keyFont{\section{Keywords:}
knee rehabilitation; muscle strength assessment; Hill-type musculoskeletal model; inverse dynamics; musculoskeletal indeterminacy; markerless motion capture; subject-specific calibration}

\end{abstract}"""

ab_i = t.find("\\begin{abstract}")
ab_j = t.find("\\end{abstract}")
if ab_i < 0 or ab_j < 0:
    print("[FAIL] 找不到 abstract"); sys.exit(1)
t = t[:ab_i] + NEW + t[ab_j + len("\\end{abstract}"):]

def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S).group(1)
tot = 0
for lbl in ("Background", "Objective", "Methods", "Results", "Conclusion"):
    m = re.search(r"\\textbf\{" + lbl + r":\}(.*?)(?=\\textbf\{|\\tiny)", ab, re.S)
    if m:
        w = wc(m.group(1)); tot += w
        print("  %-12s %4d 词" % (lbl, w))
print("  %-12s %4d 词  (限制 350)  %s" % ("正文合计", tot, "OK" if tot <= 350 else "仍超 %d" % (tot - 350)))

io.open(P, "w", encoding="utf-8", newline="").write(t)
sys.exit(0 if tot <= 350 else 1)
