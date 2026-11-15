#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step1f_abstract_final.py — 摘要定稿 (<=350 词)
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

REPL = [
# Objective 压缩
("To determine whether, and mechanistically why, an EMG-free Hill-type pipeline can estimate knee "
 "moments from kinematics alone, we tested whether (1)~kinematic processing preserves input fidelity, "
 "(2)~learned residual correction recovers agreement with inverse dynamics, and (3)~it transfers to a "
 "second subject without retraining.",
 "To determine whether, and mechanistically why, an EMG-free Hill-type pipeline can estimate knee "
 "moments from kinematics alone, we tested whether it (1)~preserves input fidelity, (2)~recovers "
 "agreement with inverse dynamics after residual correction, and (3)~transfers to a second subject "
 "without retraining."),

# Methods 压缩
("Reference data came from two AddBiomechanics subjects: AB06 (male, 74.8~kg, 1.80~m) and AB07 "
 "(female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics "
 "without EMG or force plates, augmented by a gradient boosting machine residual correction trained on "
 "AB06 splits~2--4 and tested on held-out splits~0--1 (97 trials); transfer applied it to AB07 "
 "unchanged (95 trials). Ablation and permutation importance isolated what it computes.",
 "Reference data came from two AddBiomechanics subjects, AB06 (male, 74.8~kg, 1.80~m) and AB07 "
 "(female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics "
 "without EMG or force plates, augmented by a gradient boosting machine residual correction trained on "
 "AB06 splits~2--4 and tested on held-out splits~0--1 (97 trials); transfer applied it unchanged to "
 "AB07 (95 trials). Ablation isolated what it computes."),

# Results 压缩
("Kinematic processing preserved input fidelity (knee RMSE~=~0.082$^{\\circ}$), and the physical model "
 "supplied a measurable share of accuracy (removing its output cost 21.0\\% of the RMSE reduction). "
 "The learned correction earned almost none of that benefit, reducing to a single global rescaling of "
 "the output that a two-parameter linear model matched to within 0.2\\% (22.00 vs.\\ "
 "21.96~N$\\cdot$m). Corrected-pipeline within-trial agreement stayed poor (ICC(2,1)~=~0.144; "
 "$r$~=~0.226), and correction merely reversed the peak-moment error from an 87\\% overestimation to a "
 "26.4\\% underestimation.",
 "Kinematic processing preserved input fidelity (knee RMSE~=~0.082$^{\\circ}$), and the physical model "
 "supplied a measurable share of accuracy (removing its output cost 21.0\\% of the RMSE reduction). "
 "The learned correction earned almost none of that benefit, reducing to a global rescaling of the "
 "output that a two-parameter linear model matched to within 0.2\\% (22.00 vs.\\ 21.96~N$\\cdot$m). "
 "Corrected within-trial agreement stayed poor (ICC(2,1)~=~0.144; $r$~=~0.226), and correction merely "
 "reversed the peak-moment error from an 87\\% overestimation to a 26.4\\% underestimation."),

("Pooled RMSE is thus unreliable here, a constant predictor carrying no waveform information having "
 "scored lower than every fitted model (21.75~N$\\cdot$m). Minimal detectable change was "
 "20.4~N$\\cdot$m (26.9\\% of mean trial-peak moment).",
 "Pooled RMSE is thus unreliable here, a constant predictor carrying no waveform information having "
 "scored lower than every fitted model (21.75~N$\\cdot$m). Minimal detectable change was "
 "20.4~N$\\cdot$m."),

# Conclusion 压缩
("An EMG-free Hill-type pipeline preserves kinematics and extracts real but bounded value from its "
 "physical backbone, yet recovers neither the knee moment waveform nor its amplitude. The failure is "
 "mechanistic: the learned correction is a fixed, subject-specific rescaling that cannot adapt to a new "
 "individual. Its minimal detectable change exceeds the 20--40\\% deficits reported clinically, "
 "confining this configuration to population-level screening; individual monitoring requires "
 "subject-specific load calibration, not a larger correction model.",
 "An EMG-free Hill-type pipeline preserves kinematics and extracts real but bounded value from its "
 "physical backbone, yet recovers neither the knee moment waveform nor its amplitude. The failure is "
 "mechanistic: the learned correction is a fixed, subject-specific rescaling that cannot adapt to a new "
 "individual. Its minimal detectable change exceeds the 20--40\\% deficits reported clinically, "
 "confining this configuration to population-level screening; individual monitoring requires "
 "subject-specific load calibration."),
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
print("  %-12s %4d 词  (限制 350)  %s" % ("正文合计", tot, "OK ✓" if tot <= 350 else "仍超 %d" % (tot - 350)))
print("  命中 %d / %d" % (ok, len(REPL)))
sys.exit(0 if tot <= 350 and not miss else 1)
