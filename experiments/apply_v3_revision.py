#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v3_revision.py — 将 v3 审阅方案落到 main.tex
================================================================
所有操作均带断言：只有全部匹配成功才写回文件。
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

P = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
text = io.open(P, encoding="utf-8").read()
lines = text.split("\n")


def find_line(prefix, start=0):
    idx = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    idx = [i for i in idx if i >= start]
    assert len(idx) == 1, f"prefix not unique: {prefix[:60]!r} -> {len(idx)}"
    return idx[0]


def replace_line(prefix, new, start=0):
    i = find_line(prefix, start)
    lines[i] = new
    return i


def delete_lines(*prefixes):
    idx = sorted((find_line(p) for p in prefixes), reverse=True)
    for i in idx:
        del lines[i]


def insert_before(prefix, block, start=0):
    i = find_line(prefix, start)
    lines[i:i] = block.split("\n")


def sub(old, new, count=1):
    """在（已做过行级编辑的）文本上做子串替换，并回写到 lines。"""
    global lines
    t = "\n".join(lines)
    n = t.count(old)
    assert n == count, f"substring count {n} != {count}: {old[:70]!r}"
    lines = t.replace(old, new).split("\n")


# ────────────────────────────────────────────────────────────────
# 1. TITLE
# ────────────────────────────────────────────────────────────────
replace_line(
    r"\title{Operating Boundaries",
    r"\title{Missing Load Information Does Not Explain the Amplitude Error of "
    r"Electromyography-Free Knee Moment Estimation: A Seven-Subject Substitution "
    r"and Calibration Analysis}")

# ────────────────────────────────────────────────────────────────
# 2. ABSTRACT
# ────────────────────────────────────────────────────────────────
replace_line(
    "Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate ligament rec",
    "Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate "
    "ligament reconstruction (ACLR) remains confined to laboratories by the cost of "
    "isokinetic dynamometry and instrumented gait analysis. Deriving knee moments from "
    "kinematics alone is mechanically indeterminate, and the standard explanation for the "
    "resulting amplitude error is that the external load is not measured.")

replace_line(
    "We asked whether an electromyography-free Hill-type pipeline (1)~preserves",
    "We asked whether an electromyography-free Hill-type pipeline (1)~preserves input "
    "fidelity, (2)~recovers agreement with inverse dynamics after residual correction, "
    "(3)~transfers that correction to new subjects without retraining, and (4)~owes its "
    "amplitude error to the missing load.")

replace_line(
    "Data came from seven AddBiomechanics subjects",
    "Data came from seven AddBiomechanics subjects (AB06, AB07, AB09--AB13). A Hill-type "
    "model estimated knee moments from marker-derived kinematics without electromyography "
    "or force plates, augmented by a gradient boosting machine correction trained on AB06 "
    "splits~2--4 and tested on held-out splits~0--1 (97 trials); it was applied unchanged to "
    "the other six subjects (593 trials) and retrained leave-one-subject-out. In a "
    "single-factor substitution, the template vertical ground reaction force (GRF) was "
    "replaced by the instrumented-treadmill measurement on the same 97 trials.")

replace_line(
    "Kinematic processing preserved input fidelity (knee root-mean-square error",
    "Kinematic processing preserved input fidelity (knee root-mean-square error, "
    "RMSE,~=~0.082$^{\\circ}$). The uncorrected physical model overestimated the peak knee "
    "extension moment by 87\\% (142.3 versus 75.9~N$\\cdot$m), and the error was carried by "
    "the load-to-moment transfer term (RMS 50.3~N$\\cdot$m; reference RMS 24.9~N$\\cdot$m) "
    "rather than by the load: substituting the measured GRF raised per-trial RMSE from "
    "53.22 to 57.12~N$\\cdot$m (worse in 70/97 trials, sign test $p$~$<$~0.001) and left "
    "the peak error at 85\\%. The learned correction lowered pooled RMSE to "
    "24.53~N$\\cdot$m but reduced to a two-parameter rescaling (21.96 versus "
    "22.00~N$\\cdot$m, 0.2\\%) without improving within-trial agreement (intraclass "
    "correlation coefficient, ICC(2,1),~=~0.144). Retrained across six subjects, the "
    "correction improved pooled RMSE (47.06 to 19.99~N$\\cdot$m), ICC(2,1) (0.118 to "
    "0.343) and $r$ (0.141 to 0.335) in 7/7 folds, yet beat a training-set constant "
    "predictor in only 3/7. A single scalar fitted on the other trials of the session "
    "recovered pooled RMSE to 21.78~N$\\cdot$m.")

replace_line(
    "Residual correction transfers waveform structure and bias",
    "The amplitude error is a fixed gain in the transfer from load to moment, not missing "
    "load information, and one calibrated scalar absorbs it; waveform agreement remains "
    "poor and is not restored by calibration. With a minimal detectable change of "
    "20.4~N$\\cdot$m (26.9\\% of the trial-peak moment), 2.7 times the 10\\% limb-symmetry "
    "margin used for return-to-sport decisions, this configuration supports population-level "
    "screening only, in seven healthy adults during level walking.")

replace_line(
    "knee rehabilitation; muscle strength assessment",
    r"knee rehabilitation; muscle strength assessment; Hill-type musculoskeletal model; "
    r"inverse dynamics; musculoskeletal indeterminacy; load substitution; amplitude calibration}")

# ────────────────────────────────────────────────────────────────
# 3. INTRODUCTION (last paragraph)
# ────────────────────────────────────────────────────────────────
replace_line(
    "We address this question with a three-tier assessment",
    "We address this question with a multi-level assessment of the BiomechEngine pipeline, "
    "a lightweight, Hill-type framework that estimates knee joint moments from kinematic "
    "input alone; each result is paired with a mechanistic account of the underlying "
    "limitation. We tested four hypotheses: (1)~kinematic processing preserves input "
    "joint-angle fidelity, (2)~learned residual correction recovers agreement between "
    "estimated and inverse-dynamics torque waveforms, (3)~the learned correction transfers "
    "to new subjects without retraining, and (4)~the amplitude error is attributable to the "
    "unmeasured external load. A fifth, consistency-level analysis mapped derived strength "
    "indices against a population normative database. Hypotheses~(2) and~(3) were not "
    "supported, and hypothesis~(4) was rejected by a direct substitution experiment. The "
    "failure is not a missing load but a missing scale: supplying the measured load leaves "
    "the error unchanged, a single calibrated scalar removes most of it, and the waveform "
    "error survives both. Using an open-access benchmark dataset from AddBiomechanics "
    "\\citep{werling2023addbiomechanics}, with primary evaluation on subject AB06 and "
    "cross-subject assessment on six further subjects, we show that the learned correction "
    "collapses to a single subject-specific rescaling of the physical model's output. This "
    "collapse accounts for both the apparent accuracy gain and the failure to transfer, and "
    "the resulting minimal detectable change exceeds the strength deficits the tool was "
    "intended to track. These findings delineate what a kinematic-only formulation can "
    "support and identify amplitude calibration, rather than a more expressive correction "
    "model or a better load estimate, as the prerequisite for clinical use.")

# ────────────────────────────────────────────────────────────────
# 4. METHODS: empirical coefficients + reference plausibility + design
# ────────────────────────────────────────────────────────────────
sub("the thigh gravitational contribution factor (0.30).",
    "the thigh gravitational contribution factor (0.30), and the 0.5 factor applied to the "
    "ground-reaction moment term.")

sub("(median trial-peak 71.3~N$\\cdot$m, consistent with the magnitude of the knee "
    "extension moment in level walking)",
    "(median trial-peak 71.3~N$\\cdot$m, or 0.95~N$\\cdot$m/kg, at the upper end of the "
    "0.4--0.8~N$\\cdot$m/kg range reported for level walking \\citealp{winter2009biomechanics, "
    "perry2010gait}; a systematic offset in the reference would shift absolute errors but "
    "not the internal comparisons on which the conclusions rest)")

replace_line(
    r"\subsection{Ablation Design: Separating the Physical and Learned Contributions}",
    r"\subsection{Ablation, Load Substitution and Calibration Design}")

replace_line(
    "To determine what the learned correction contributes beyond the physical model, and what the physical model contributes beyond the learned correction, we conducted a controlled ablation",
    "To determine what the learned correction contributes beyond the physical model, and "
    "what the physical model contributes beyond the learned correction, we conducted a "
    "controlled ablation on the correction model's own 15-feature set (Supplementary "
    "Section~S8). Two further single-factor experiments located the mechanism. In the "
    "load-substitution experiment, the template vertical ground reaction force was replaced, "
    "frame for frame, by the instrumented-treadmill measurement stored in the same "
    "\\texttt{b3d} file, with every other code path unchanged; this is an oracle condition, "
    "unavailable in deployment, that removes the load approximation while leaving the "
    "model's transfer from load to moment intact (Supplementary Section~S12). In the "
    "calibration experiment, the two coefficients of an affine map were fitted on all trials "
    "of the session except one and applied, without further fitting, to the held-out trial, "
    "iterated over the 97 trials; this leave-one-trial-out design tests whether a single "
    "subject-level scalar replaces the learned correction (Supplementary Section~S13).")

# ────────────────────────────────────────────────────────────────
# 5. RESULTS: Tier 1 compression
# ────────────────────────────────────────────────────────────────
replace_line(
    "Kinematic processing introduced negligible distortion relative to the raw OpenSim IK reference",
    "Kinematic processing introduced negligible distortion relative to the raw OpenSim IK "
    "reference (Table~\\ref{tab:validation}, Figure~\\ref{fig:fig1_tier1}). For the knee "
    "angle, RMSE was 0.082~$\\pm$~0.096$^{\\circ}$, MAE 0.033~$\\pm$~0.022$^{\\circ}$, "
    "ICC(2,1)~$\\approx$~1.000 and Pearson~$r$~=~0.99995 across 208 trials (96,107 frames), "
    "with a mean Bland--Altman bias of $-$0.0001$^{\\circ}$ and 95\\% limits of agreement of "
    "[$-$0.161$^{\\circ}$, 0.161$^{\\circ}$]; over 99\\% of frame-wise differences were below "
    "0.5$^{\\circ}$. The ankle and hip angles behaved similarly (RMSE 0.123 and "
    "0.161$^{\\circ}$; $r$~=~0.99975 and 0.99869), and all three joints met the \\textit{a "
    "priori} criterion of RMSE~$<$~2$^{\\circ}$. Because both the processed and the reference "
    "series derive from the same inverse-kinematics solution, this tier establishes "
    "processing fidelity only and not model accuracy.")

# ────────────────────────────────────────────────────────────────
# 6. RESULTS: Tier 3 compression + remove duplicated anchor paragraph
# ────────────────────────────────────────────────────────────────
replace_line(
    "Tier~3 assessed whether the derived muscle strength indices carry clinical face validity",
    "Tier~3 assessed whether the derived muscle strength indices are internally consistent "
    "with an established population normative database, not whether they are independently "
    "valid. (a)~\\textit{Maximum strength capacity}: the pipeline's Hill-type model estimated "
    "the subject's maximum voluntary knee extension torque from anthropometric and kinematic "
    "parameters. (b)~\\textit{Dynamic utilisation during walking}: the torque generated "
    "across the 97 walking trials was expressed as a percentage of that capacity. The "
    "composite strength index (0--100, with quadriceps and hamstring subscores) was computed "
    "with fixed weights (torque 45\\%, range of motion 25\\%, angular velocity 20\\%, "
    "mechanical work 10\\%) that are pre-theoretical and not data-optimised. Scores were "
    "mapped against the age- and gender-matched (male, 20--40 years) distribution of the "
    "Chinese adult isokinetic normative database \\citep{liu2025normative} (n~=~2,208; five "
    "age bands pooled into three as implemented in the pipeline, which alters band means and "
    "standard deviations relative to the publication). The maximum-torque coefficients were "
    "calibrated so that a reference 70~kg adult maps to the population mean "
    "(2.39~N$\\cdot$m/kg); the analysis is therefore an internal-consistency check, and a "
    "sensitivity analysis perturbed the anchor within $\\pm$1.5~SD of the normative mean "
    "(0.482~N$\\cdot$m/kg; Section~\\ref{sec:tier3res}).")

delete_lines(
    "\\noindent The maximum-torque estimation coefficients",
    "\\noindent The quadriceps, hamstring, gastrocnemius and plantarflexor subscores")

delete_lines(
    "\\noindent\\textit{Sensitivity of the Tier~3 percentile to the calibration anchor.}")

_t3 = [i for i, l in enumerate(lines)
       if l.startswith(r"\subsection{Tier 3: Clinical Face Validity}")]
assert len(_t3) == 2, f"Tier 3 headings: {len(_t3)}"
lines[_t3[1]] = r"\subsection{Tier 3: Internal Consistency of the Strength Index}"

delete_lines(
    r"\subsubsection{Maximum Strength Capacity}",
    r"\subsubsection{Dynamic Strength Utilisation During Walking}",
    "During level-ground walking, subject AB06 generated a composite strength index",
    "\\textit{Interpretation of the Tier~3 percentile.}",
    "\\textbf{Note:} As a proof-of-concept exploration, we also report the pipeline's H/Q ratio")

replace_line(
    "The BiomechEngine pipeline estimated subject AB06's maximum isokinetic knee extension torque",
    "The pipeline estimated AB06's maximum isokinetic knee extension torque at "
    "239.4~N$\\cdot$m (3.20~N$\\cdot$m/kg), which corresponds to P95.4 (z~=~1.68) of the "
    "age- and gender-matched distribution (male, 20--40 years) of the Chinese normative "
    "database \\citep{liu2025normative} (Figure~\\ref{fig:fig6_tier3}). Because the "
    "maximum-torque coefficients were calibrated so that a reference 70~kg adult maps to the "
    "population mean, this value is an internal-consistency check and not an independent "
    "validation: it shows that the anthropometric scaling places an above-average-sized "
    "healthy man in the expected upper region, nothing more. The dependence is quantifiable. "
    "Perturbing the calibration anchor within $\\pm$1.5~SD of the normative mean "
    "(0.482~N$\\cdot$m/kg) moved the derived percentile from P88.0 through P95.4 to P98.6, a "
    "spread of 10.6 percentile points produced by one coefficient; without an independent "
    "amplitude reference the percentile is therefore no better identified than the moment it "
    "is computed from. The composite walking index was 42.2~$\\pm$~6.7/100 (quadriceps "
    "44.3~$\\pm$~7.1, hamstring 42.2~$\\pm$~6.7), corresponding to a torque utilisation of "
    "23.5~$\\pm$~8.5\\% of the estimated maximum capacity, consistent with the submaximal "
    "nature of level walking but not an independent measurement of effort. The H/Q ratio "
    "(0.37~$\\pm$~0.17, coefficient of variation 46\\%) is a by-product of two estimated "
    "quantities and, at the signal-to-noise ratio of the flexor moment during walking, "
    "should be read as a model output rather than as a flexor-strength estimate "
    "\\citep{loeza2023hq}.")

# ────────────────────────────────────────────────────────────────
# 7. RESULTS: load substitution (after GRF validation)
# ────────────────────────────────────────────────────────────────
insert_before(
    r"\subsection{Markerless-Compatible Kinematic Noise Robustness}",
    r"""\subsection{Load Substitution: Replacing the Template with the Measured Force}
\label{sec:loadsub}

Because the measured vertical ground reaction force is available in the benchmark data, the
template could be replaced by the true load without changing any other part of the pipeline.
This isolates the load approximation from the transfer function that converts load into
moment. Table~\ref{tab:loadsub} reports the paired comparison on the same 97 trials. Against
the template condition, the oracle condition increased per-trial RMSE from 53.22~$\pm$~15.53
to 57.12~$\pm$~20.75~N$\cdot$m (mean difference $+$3.90~$\pm$~8.75~N$\cdot$m; higher in 70
of 97 trials; sign test $p$~$<$~0.001; median change $+$9.8\%), left the peak-moment error
essentially unchanged ($+$87.5\% to $+$85.2\%), and did not improve within-trial agreement
(ICC(2,1) 0.107 to 0.114) or the frame-level correlation ($r$ 0.283 to 0.249). A decomposed
account of the physical model shows why: the reference moment has an RMS of
24.9~N$\cdot$m, whereas the load-to-moment term alone has an RMS of 50.3~N$\cdot$m and a mean
of $+$36.9~N$\cdot$m, against 6.2~N$\cdot$m for the gravitational and 2.4~N$\cdot$m for the
inertial terms. The amplitude error therefore resides in the transfer from load to moment,
not in the load. Supplying the measured force does not correct a term whose gain is wrong; it
supplies a slightly larger force to a term that is already too large.

\begin{table}[htbp]
\centering
\caption{Load substitution on the same 97 held-out trials. In the oracle condition the
template vertical ground reaction force was replaced frame for frame by the
instrumented-treadmill measurement; every other code path was unchanged. Values are means
over trials unless stated. ICC(2,1): intraclass correlation coefficient computed within each
trial.}
\label{tab:loadsub}
\footnotesize
\begin{tabular}{@{}lcc@{}}
\hline
Quantity & Template (deployable) & Measured force (oracle) \\
\hline
Per-trial RMSE (N$\cdot$m) & 53.22 $\pm$ 15.53 & 57.12 $\pm$ 20.75 \\
Pooled frame-level RMSE (N$\cdot$m) & 51.57 & 58.05 \\
Mean estimated trial peak (N$\cdot$m) & 142.3 & 140.6 \\
Peak-moment error & $+$87.5\% & $+$85.2\% \\
Within-trial ICC(2,1) & 0.107 & 0.114 \\
Pearson $r$, mean of per-trial & 0.283 & 0.249 \\
\hline
\end{tabular}
\end{table}
""")

# ────────────────────────────────────────────────────────────────
# 8. RESULTS: calibration (before transfer subsection)
# ────────────────────────────────────────────────────────────────
insert_before(
    r"\subsection{Does the Correction Transfer Across Subjects?}",
    r"""\subsection{Amplitude Calibration with a Single Scalar}
\label{sec:calibration}

If the error is a fixed affine distortion of the model's own output, a two-coefficient map
fitted on other trials should reproduce most of the correction's accuracy. Fitting $\alpha$
and $\beta$ on the remaining 96 trials of the session and applying them, without further
fitting, to the held-out trial gave a pooled RMSE of 21.78~N$\cdot$m (scale only, with no
offset: 21.81~N$\cdot$m), below the 15-feature correction retrained on the same held-out
splits (21.96~N$\cdot$m) and below the published correction as implemented in the engine
(24.53~N$\cdot$m). The fitted scale was consistent across folds ($\alpha$ = 0.0523~$\pm$~0.0020;
$\beta$ = 3.13~$\pm$~0.19~N$\cdot$m). Amplitude error is therefore one session-level
parameter, not a state-dependent surface, which is what a fixed gain predicts. Two limits
apply. The calibration used inverse-dynamics reference moments, so it establishes the
sufficiency and stability of one scalar, not a protocol that dispenses with a laboratory
reference; obtaining the scalar from a known external load or a small dynamometry subsample
is the open problem. And the comparison is within one session, so between-session drift
remains untested.
""")

# ────────────────────────────────────────────────────────────────
# 9. DISCUSSION rewrites
# ────────────────────────────────────────────────────────────────
replace_line(
    "This study provides a multi-level feasibility assessment",
    "This study provides a multi-level assessment of a lightweight kinematic-to-joint-moment "
    "pipeline, and locates its error. (1)~Kinematic processing fidelity was near-perfect "
    "(RMSE~$<$~0.3$^{\\circ}$, ICC~$\\approx$~1.000 for all joints). (2)~The physical model "
    "overestimated the knee moment by a factor of about two, with a large positive offset, "
    "and the error was carried by the load-to-moment transfer term rather than by the load: "
    "replacing the template with the measured force did not reduce it. (3)~A learned "
    "correction improved average agreement but reduced to a two-parameter rescaling that a "
    "single calibrated scalar reproduces. (4)~Derived strength indices were internally "
    "consistent with the normative range, which is a consistency check rather than a "
    "validation. The published correction was trained on AB06 ramp and stair trials and "
    "evaluated on held-out level-ground walking, so its 49.7\\% RMSE improvement is "
    "confounded by activity domain; Section~\\ref{sec:loso} removes that confound.")

replace_line(
    "The principal result is that two findings qualify",
    "The principal result is that the apparent success of the correction and its failure to "
    "transfer are two consequences of one property: the physical model's error is a fixed "
    "affine distortion of its own output. Three findings establish this. First, the "
    "uncorrected model overestimated the peak moment by 87\\%, and its load-to-moment term "
    "alone had twice the RMS of the reference. Second, replacing the template load with the "
    "measured load did not reduce the error (Section~\\ref{sec:loadsub}), so the missing "
    "trial-specific load information is not what limits accuracy. Third, a two-coefficient "
    "map fitted on other trials reproduces the 15-feature correction to within 0.2\\% and "
    "recovers pooled RMSE to 21.78~N$\\cdot$m (Section~\\ref{sec:calibration}), whereas a "
    "correction trained on one subject and applied to another reverses the sign of every "
    "waveform metric (Section~\\ref{sec:transfer}). The correction improves average error by "
    "removing a bias, and compresses dynamic range as it does so; it cannot recover a "
    "waveform that the physical model does not already contain.")

replace_line(
    "The physical pathway receives a load input whose timing is unrelated",
    "The load is not the limiting input. The template reproduces the peak force to within "
    "8\\% and yet correlates essentially zero with the measured waveform ($r$ = 0.016, "
    "Section~\\ref{sec:grfresults}), so it carries no trial-specific information; that much "
    "was already clear. What the substitution experiment adds is that this absence is not "
    "what limits accuracy. When the measured force is supplied, the model does not become "
    "more accurate: it becomes slightly less accurate, because the true force is on average "
    "13\\% larger than the template and the term that converts force into moment "
    "overestimates by a factor of about two. The error is therefore located downstream of "
    "the load, in the fixed transfer from force to moment---the shank-based moment arm, the "
    "0.5 scaling factor and the angle-and-velocity sign heuristic disclosed in "
    "Section~\\ref{sec:pipeline}. None of these was calibrated against data, and all of them "
    "are constant across subjects and trials.")

replace_line(
    "The ablation shows what the learned correction does when faced with that underdetermined input.",
    "That fixed transfer also explains what the learned correction does. The correction "
    "reduces to a global rescaling of the physical output, a factor of approximately 0.079 "
    "plus a constant offset of 5.73~N$\\cdot$m, and a two-parameter linear form of exactly "
    "this kind reproduces all but 0.2\\% of the full non-linear model's held-out RMSE. A "
    "single scalar fitted on other trials reproduces the same accuracy "
    "(Section~\\ref{sec:calibration}). The mechanism accounts for all three Tier~2 "
    "observations at once. It lowers average absolute error because it removes a systematic "
    "amplitude offset; it lowers the linear association that Pearson~$r$ measures because a "
    "fixed rescaling compresses the corrected estimates toward a central band regardless of "
    "the true instantaneous moment; and it reverses the direction of peak-moment error, from "
    "an 87\\% overestimation to a 26.4\\% underestimation, because compression scales the "
    "largest values most. This is amplitude attenuation by rescaling, not statistical "
    "``regression to the mean'' in the classical sense.")

sub("and it defines the operational boundary of the tool as temporal screening for gross "
    "abnormalities rather than quantitative moment estimation.",
    "so the pipeline can order trials by magnitude but cannot track an individual's moment "
    "over time; on this evidence it supports neither waveform-based temporal screening nor "
    "individual magnitude monitoring.")

# Discussion: remove duplicated transfer paragraph, rewrite the calibration proposal
delete_lines("\\noindent\\textit{Does the correction transfer across subjects?}")

replace_line(
    "To overcome this generalisation barrier without sacrificing",
    "To remove that barrier without abandoning the lightweight deployment profile, the target "
    "is a single subject-level amplitude scalar obtained outside the laboratory, not a larger "
    "correction model. Three routes are plausible and can be compared within one session: a "
    "known external load (for example a weighted chair-rise or a fixed-resistance task) used "
    "to anchor the moment scale; a sparse dynamometry subsample (one or two maximal efforts) "
    "used to calibrate the same scalar; or a population prior applied to the physical model's "
    "anthropometric envelope. Each supplies the missing scale without requiring per-trial "
    "ground reaction forces, and each can be judged against the 20.4~N$\\cdot$m threshold "
    "established above.")

# Limitations: replace the GRF-hypothesis paragraph
replace_line(
    "\\noindent\\textit{The ground reaction force input remains a hypothesis",
    "\\noindent\\textit{The load substitution rules out the load, but not the transfer "
    "function.} Replacing the template with the measured force left the amplitude error "
    "intact (Section~\\ref{sec:loadsub}), so the approximation that the template embodies is "
    "not the limiting factor. That result does not identify which element of the transfer "
    "from force to moment is responsible: the shank-based moment arm, the 0.5 scaling factor "
    "and the angle-and-velocity sign heuristic were not varied independently, and doing so is "
    "the natural next experiment. What can be said is that the error behaves like a constant "
    "of the model rather than like a property of the data, which is consistent with those "
    "constants and inconsistent with an intrinsic limit of EMG-free Hill-type modelling.")

# Ethnicity subsection -> two sentences in limitations
delete_lines(
    r"\subsection{Ethnicity and Population Mismatch}",
    "The Tier~3 normative comparison used the Liu et al.\\ (2025) Chinese adult isokinetic database")

insert_before(
    "\\subsection{Future Directions: Clinical Translation Trajectory}",
    "\\noindent\\textit{Population mismatch.} The normative comparison used a Chinese adult "
    "database while the assessment subject came from a cohort of predominantly Western "
    "European ancestry; body-mass normalisation reduces but does not remove this mismatch, "
    "and deployment must use population-matched reference data.\n")

# Future directions: replace the calibration speculation
replace_line(
    "A key insight from the present study is that the physical Hill-type model",
    "A key implication is that the quantity requiring calibration is the amplitude scale of "
    "the physical moment, not the load input and not the complexity of the correction model. "
    "A universal anthropometric envelope plus one subject-level scalar is therefore the "
    "minimal configuration worth testing in patients, and it is testable without force "
    "plates. The calibration study should be designed around the decision margin rather than "
    "around correlation: with a minimal detectable change of 20.4~N$\\cdot$m against the "
    "7.6~N$\\cdot$m margin implied by a 90\\% limb symmetry index, the target is a threefold "
    "reduction in trial-to-trial variability, and the primary outcome should be whether that "
    "target is met.")

# ────────────────────────────────────────────────────────────────
# 10. CONCLUSION
# ────────────────────────────────────────────────────────────────
replace_line(
    "We characterised a lightweight, electromyography-free Hill-type pipeline",
    "We characterised a lightweight, electromyography-free Hill-type pipeline for knee joint "
    "moment estimation from kinematics, and located the boundary within which it operates. "
    "Its error is not a missing load: substituting the measured ground reaction force left "
    "per-trial RMSE unchanged (53.22 to 57.12~N$\\cdot$m, worse in 70/97 trials), because the "
    "load-to-moment term already overestimates by a factor of about two. The error is a fixed "
    "affine distortion of the model's own output: a two-parameter rescaling reproduces a "
    "15-feature learned correction to within 0.2\\%, and a single scalar fitted on other "
    "trials of the session recovers pooled RMSE to 21.78~N$\\cdot$m. Under "
    "leave-one-subject-out training the correction improved waveform agreement in 7/7 folds "
    "(ICC 0.118 to 0.343; pooled $r$ 0.141 to 0.335) yet beat a training-set constant in only "
    "3/7, so what transfers is relative waveform structure, not amplitude.")

replace_line(
    "Correction therefore recovers waveform structure and removes bias",
    "Amplitude and waveform therefore fail for different reasons and require different "
    "remedies. Amplitude is a single session-level parameter that a scalar calibration "
    "absorbs; waveform agreement remains poor after correction (within-trial ICC(2,1) 0.144), "
    "is not improved by supplying the true load, and is not addressed by any rescaling. With "
    "a minimal detectable change of 20.4~N$\\cdot$m (26.9\\% of the mean trial-peak moment), "
    "2.7 times the 7.6~N$\\cdot$m margin implied by a 90\\% limb symmetry index, the present "
    "configuration supports population-level screening only. The assessment remains "
    "marker-based, confined to seven healthy adults and to level-ground walking, and Tier~3 "
    "is an internal-consistency check rather than an independent validation.")

# ────────────────────────────────────────────────────────────────
# 11. MDC paragraph: add LSI decision margin
# ────────────────────────────────────────────────────────────────
sub("Establishing whether the pipeline can track such deficits requires the dynamometry "
    "comparison identified in the Future Directions discussion.",
    "It can also be compared with a decision margin: return-to-sport criteria after ACLR use "
    "a limb symmetry index of at least 90\\%, which requires resolving a 10\\% between-limb "
    "difference \\citep{grindem2016rts}, and 10\\% of a 75.9~N$\\cdot$m trial peak is "
    "7.6~N$\\cdot$m, so the pipeline's repeatability is 2.7 times coarser than the margin it "
    "would need to resolve. Establishing whether it can track deficits of that size, rather "
    "than only larger ones, requires the dynamometry comparison identified in the Future "
    "Directions discussion.")

# ────────────────────────────────────────────────────────────────
# 12. Preprint marker
# ────────────────────────────────────────────────────────────────
sub("OpenCap Monocular extends this to a single smartphone video",
    "OpenCap Monocular, reported as a preprint, extends this to a single smartphone video")

# ────────────────────────────────────────────────────────────────
# 13. Supplementary Material statement
# ────────────────────────────────────────────────────────────────
insert_before(
    r"\bibliographystyle{Frontiers-Harvard}",
    "\\section*{Supplementary Material}\n"
    "Supplementary Sections S1--S13 accompany this article: reproducibility (S1), "
    "implementation inconsistency (S2), extraction fidelity (S3), ground reaction force "
    "validation (S4), anthropometric sensitivity (S5), retirement of the variance-ratio index "
    "(S6), kinematic noise (S7), ablation design (S8), training--evaluation considerations "
    "(S9), seven-subject replication (S10), leave-one-subject-out transfer (S11), load "
    "substitution (S12), and calibration analysis (S13).\n")

# ────────────────────────────────────────────────────────────────
# write
# ────────────────────────────────────────────────────────────────
io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print("OK: main.tex written;", len(lines), "lines")
