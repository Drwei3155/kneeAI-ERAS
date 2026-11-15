#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step1e_abstract_trim2.py — 摘要最终削减到 <=350 词
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

REPL = [
# Background: 首句大幅压缩 (临床重要性可省, 摘要核心是"为何受限")
("Knee muscle strength assessment is central to monitoring recovery after total knee arthroplasty (TKA) "
 "and anterior cruciate ligament reconstruction (ACLR), yet gold-standard methods need laboratory "
 "equipment unavailable in most clinical settings.",
 "Knee muscle strength assessment after total knee arthroplasty (TKA) and anterior cruciate ligament "
 "reconstruction (ACLR) currently requires laboratory equipment unavailable in most clinical settings."),

("Deriving joint moments from kinematics alone is mechanically indeterminate: the sagittal moment "
 "balance admits many muscle force distributions, and the two established sources of additional "
 "information, measured ground reaction force and measured muscle activation, are both absent here.",
 "Deriving joint moments from kinematics alone is mechanically indeterminate: the sagittal moment "
 "balance admits many muscle force distributions, and the two established additional information "
 "sources, measured ground reaction force and muscle activation, are both absent here."),

# Methods: 压缩
("Reference data came from two AddBiomechanics subjects: AB06 (male, 74.8~kg, 1.80~m) and AB07 "
 "(female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics "
 "without EMG or force plates, augmented by a gradient boosting machine residual correction trained on "
 "AB06 splits~2--4 and evaluated on held-out splits~0--1 (97 trials); transfer applied it to AB07 "
 "unchanged (95 trials). Ablation and permutation importance isolated what it computes.",
 "Reference data came from two AddBiomechanics subjects: AB06 (male, 74.8~kg, 1.80~m) and AB07 "
 "(female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics "
 "without EMG or force plates, augmented by a gradient boosting machine residual correction trained on "
 "AB06 splits~2--4 and tested on held-out splits~0--1 (97 trials); transfer applied it to AB07 "
 "unchanged (95 trials). Ablation and permutation importance isolated what it computes."),

# Results: 压缩
("Kinematic processing preserved input fidelity (knee RMSE~=~0.082$^{\\circ}$), and the physical model "
 "supplied a measurable share of accuracy (removing its output cost 21.0\\% of the RMSE reduction). "
 "The learned correction earned almost none of its apparent benefit, reducing to a single global "
 "rescaling of that output that a two-parameter linear model matched to within 0.2\\% (RMSE 22.00 "
 "vs.\\ 21.96~N$\\cdot$m).",
 "Kinematic processing preserved input fidelity (knee RMSE~=~0.082$^{\\circ}$), and the physical model "
 "supplied a measurable share of accuracy (removing its output cost 21.0\\% of the RMSE reduction). "
 "The learned correction earned almost none of that benefit, reducing to a single global rescaling of "
 "the output that a two-parameter linear model matched to within 0.2\\% (22.00 vs.\\ "
 "21.96~N$\\cdot$m)."),

("Because a fixed rescaling is a property of the subject and session and not of the gait state, it did "
 "not transfer: applied unchanged to AB07 it lowered pooled RMSE from 30.91 to 19.51~N$\\cdot$m while "
 "driving ICC(2,1) to $-$0.046 and reversing the sign of $r$. Pooled RMSE is thus unreliable here, a "
 "constant predictor carrying no waveform information having scored lower than every fitted model "
 "(21.75~N$\\cdot$m). Minimal detectable change was 20.4~N$\\cdot$m (26.9\\% of mean trial-peak moment).",
 "Because such a rescaling is a property of subject and session, not of gait state, it did not transfer: "
 "applied unchanged to AB07 it lowered pooled RMSE from 30.91 to 19.51~N$\\cdot$m while driving "
 "ICC(2,1) to $-$0.046 and reversing the sign of $r$. Pooled RMSE is thus unreliable here, a constant "
 "predictor carrying no waveform information having scored lower than every fitted model "
 "(21.75~N$\\cdot$m). Minimal detectable change was 20.4~N$\\cdot$m (26.9\\% of mean trial-peak moment)."),

# Conclusion: 压缩
("The failure is mechanistic: the learned correction is a fixed, subject-specific rescaling that cannot "
 "adapt to a new individual and that lowers pooled RMSE while destroying waveform information. Its "
 "minimal detectable change exceeds the 20--40\\% deficits reported clinically, confining this "
 "configuration to population-level screening; individual monitoring requires subject-specific load "
 "calibration, not a larger correction model.",
 "The failure is mechanistic: the learned correction is a fixed, subject-specific rescaling that cannot "
 "adapt to a new individual. Its minimal detectable change exceeds the 20--40\\% deficits reported "
 "clinically, confining this configuration to population-level screening; individual monitoring "
 "requires subject-specific load calibration, not a larger correction model."),
]

ok = miss = 0
for old, new in REPL:
    if old in t:
        t = t.replace(old, new, 1); ok += 1
    else:
        miss += 1; print("  [未命中] %s..." % old[:70])
io.open(P, "w", encoding="utf-8", newline="").write(t)

def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S).group(1)
tot = 0
for lbl in ("Background", "Objective", "Methods", "Results", "Conclusion"):
    m = re.search(r"\\textbf\{" + lbl + r":\}(.*?)(?=\\textbf\{|\\tiny)", ab, re.S)
    if m:
        w = wc(m.group(1)); tot += w
        print("  %-12s %4d 词" % (lbl, w))
print("  %-12s %4d 词  (限制 350)  %s" % ("正文合计", tot, "OK" if tot <= 350 else "仍超 %d" % (tot - 350)))
print("  命中 %d / %d" % (ok, len(REPL)))
sys.exit(0 if tot <= 350 and not miss else 1)
