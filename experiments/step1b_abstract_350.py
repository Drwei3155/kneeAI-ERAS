#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step1b_abstract_350.py — 摘要压缩至 350 词 (Frontiers 硬性限制)
================================================================================
优先级: 机制发现 > 关键数字 > 方法细节
保留: 仿射缩放(0.2%) | 不可迁移(ICC -0.046) | 池化RMSE误导(21.75) | MDC 20.4
      运动学保真(0.082) | ICC 0.144/0.055 | 峰值 87%->26.4% | 物理主干 21.0%
删除: 完整 BA 数字 | 95%CI | 敏感性分析 | Tier3 细节 | 重复的 caveat
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

ab_i = t.find("\\begin{abstract}")
ab_j = t.find("\\end{abstract}")
if ab_i < 0 or ab_j < 0:
    print("[FAIL] 找不到 abstract 环境"); sys.exit(1)

NEW = r"""\begin{abstract}

\section{}

\textbf{Background:}
Knee muscle strength assessment is central to monitoring recovery after total knee arthroplasty (TKA) and anterior cruciate ligament reconstruction (ACLR), yet the gold-standard methods need laboratory equipment and expertise unavailable in most clinical settings. Deriving joint moments from kinematics alone is, however, mechanically indeterminate: the sagittal moment balance admits many muscle force distributions, and the two established sources of additional information, measured ground reaction force and measured muscle activation, are both absent in an EMG-free, force-plate-free configuration.

\textbf{Objective:}
To determine whether, and mechanistically why, an EMG-free Hill-type pipeline can estimate knee joint moments from kinematic input alone. We tested whether (1)~kinematic processing preserves input fidelity, (2)~learned residual correction recovers agreement with inverse dynamics, and (3)~that correction transfers to a second subject without retraining.

\textbf{Methods:}
Reference kinematics and inverse dynamics came from two AddBiomechanics subjects: AB06 (male, 74.8~kg, 1.80~m) and AB07 (female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics without EMG or force-plate data, augmented by a gradient boosting machine (GBM) residual correction trained on AB06 splits~2--4 and evaluated on held-out splits~0--1 (97 trials). Cross-subject transfer applied the AB06-trained correction to AB07 unchanged (95 trials). Feature ablation and permutation importance isolated what the correction computes.

\textbf{Results:}
Kinematic processing preserved input fidelity (knee RMSE~=~0.082$^{\circ}$), and the physical model supplied a measurable share of accuracy (removing its output cost 21.0\% of the RMSE reduction). The learned correction earned almost none of its apparent benefit: it reduced to a single global rescaling of the physical model's output, which a two-parameter linear model matched to within 0.2\% (RMSE 22.00 vs.\ 21.96~N$\cdot$m). Corrected-pipeline within-trial agreement stayed poor (ICC(2,1)~=~0.144; $r$~=~0.226), and correction merely reversed the peak-moment error from an 87\% overestimation to a 26.4\% underestimation. Because a fixed rescaling is a property of the subject and session rather than of the gait state, it did not transfer: applied unchanged to AB07 it lowered pooled RMSE from 30.91 to 19.51~N$\cdot$m while driving within-trial ICC(2,1) to $-$0.046 and reversing the sign of $r$. Pooled RMSE is therefore unreliable here, as a constant predictor carrying no waveform information scored lower than every fitted model (21.75~N$\cdot$m). Minimal detectable change was 20.4~N$\cdot$m (26.9\% of the mean trial-peak moment).

\textbf{Conclusion:}
An EMG-free Hill-type pipeline preserves kinematics and extracts real but bounded value from its physical backbone, yet recovers neither the knee moment waveform nor its amplitude. The failure is mechanistic: the learned correction is a fixed, subject-specific rescaling, which cannot adapt to a new individual and which lowers pooled RMSE while destroying waveform information. A minimal detectable change exceeding the 20--40\% deficits reported clinically confines this configuration to population-level screening at most; individual monitoring requires subject-specific load calibration rather than a larger correction model.

\tiny
\keyFont{\section{Keywords:}
knee rehabilitation; muscle strength assessment; Hill-type musculoskeletal model; inverse dynamics; musculoskeletal indeterminacy; markerless motion capture; subject-specific calibration}

\end{abstract}"""

t = t[:ab_i] + NEW + t[ab_j + len("\\end{abstract}"):]
io.open(P, "w", encoding="utf-8", newline="").write(t)

# 统计
ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S).group(1)
def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
print("新摘要各部分:")
tot = 0
for lbl in ("Background", "Objective", "Methods", "Results", "Conclusion"):
    m = re.search(r"\\textbf\{" + lbl + r":\}(.*?)(?=\\textbf\{|\\tiny)", ab, re.S)
    if m:
        w = wc(m.group(1)); tot += w
        print("  %-12s %4d 词" % (lbl, w))
print("  %-12s %4d 词   (限制 350)" % ("正文合计", tot))
print("  含标题/关键词总计 %d 词" % wc(ab))
