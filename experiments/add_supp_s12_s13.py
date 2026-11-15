#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""add_supp_s12_s13.py — 补充材料新增 S12（载荷替换）与 S13（标定分析）"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()
assert t.count("\\end{document}") == 1

BLOCK = r"""
\section*{S12. Load substitution: protocol and full results}
\label{sec:loadsub-supp}

\noindent\textit{Design.} The aim was to separate the load approximation from the transfer
that converts load into moment. In the oracle condition the template vertical ground reaction
force was replaced, frame for frame, by the force measured on the instrumented treadmill and
stored in the same \texttt{b3d} file, with every other code path unchanged: the same physical
model, the same moment arm, the same 0.5 scaling factor and the same angle-and-velocity sign
rule. The condition is not available in deployment and is used only to test whether the
missing trial-specific load is what limits accuracy.

\noindent\textit{Extraction.} Because the \texttt{b3d} reader distributed with the dataset was
not available in the analysis environment, the measured force was re-extracted with a pure
Python parser of the \texttt{b3d} frame layout, validated against the trial lengths of the
extracted kinematic files (97 of 97 trials matched frame for frame) and against the aggregate
peak force previously obtained through the reference reader (mean peak 946.8 versus 934.9~N,
a difference of 1.3\%). The vertical component was taken as the sum over contact bodies of the
second force component, the convention used throughout.

\noindent\textit{Results.} Table~\ref{tab:loadsub-s} reports the paired comparison. Agreement
became slightly worse rather than better: per-trial RMSE rose by 3.90~$\pm$~8.75~N$\cdot$m
(higher in 70 of 97 trials, sign test $p$ = $1.5 \times 10^{-5}$; median change $+$9.8\%), the
peak-moment error moved from $+$87.5\% to $+$85.2\%, and neither within-trial ICC(2,1) nor the
frame-level correlation improved. The reason is visible in the decomposition below: the true
load is on average 13\% larger than the template (630.6 versus 557.9~N), and the term it feeds
is already too large.

\begin{table}[h]
\centering
\caption{Load substitution on the same 97 held-out trials (AB06, splits~0--1). Values are
means over trials unless stated. The oracle condition replaces only the force input.}
\label{tab:loadsub-s}
\small
\begin{tabular}{lcc}
\hline
Quantity & Template & Measured force (oracle) \\
\hline
Per-trial RMSE (N$\cdot$m) & 53.22 $\pm$ 15.53 & 57.12 $\pm$ 20.75 \\
Pooled frame-level RMSE (N$\cdot$m) & 51.57 & 58.05 \\
Mean estimated trial peak (N$\cdot$m) & 142.3 & 140.6 \\
Mean reference trial peak (N$\cdot$m) & 75.9 & 75.9 \\
Peak-moment error & $+$87.5\% & $+$85.2\% \\
Within-trial ICC(2,1) & 0.107 & 0.114 \\
Pearson $r$, mean of per-trial & 0.283 & 0.249 \\
Mean vertical GRF (N) & 557.9 $\pm$ 19.1 & 630.6 $\pm$ 87.0 \\
Peak vertical GRF (N) & 847.5 $\pm$ 0.0 & 946.8 $\pm$ 117.3 \\
\hline
\end{tabular}
\end{table}

\noindent\textit{Moment decomposition.} Recomputing each term of the sagittal balance with the
engine's own constants gives the following averages over the 97 trials: reference moment RMS
24.87~N$\cdot$m (mean 4.21); load-to-moment term RMS 50.28~N$\cdot$m (mean $+$36.94);
gravitational term RMS 6.20~N$\cdot$m (mean 6.10); inertial term RMS 2.36~N$\cdot$m (mean
0.12). Under the oracle load the load-to-moment term becomes slightly larger (RMS 53.82, mean
$+$40.34), which is the mechanism of the small deterioration. The amplitude error therefore
resides in a transfer term whose gain is roughly twice what the reference implies, not in the
load that feeds it.

\section*{S13. Calibration analysis: protocol and full results}
\label{sec:calibration-supp}

\noindent\textit{Design.} If the model's error is a fixed affine distortion of its own output,
a two-coefficient map fitted on other trials should reproduce most of the correction's
accuracy. For each of the 97 trials, an affine map was fitted by ordinary least squares on all
frames of the other 96 trials and applied, without further fitting, to the held-out trial.
Three quantities are reported: the two-parameter map, a scale-only map (no offset), and the
stability of the fitted scale across folds.

\noindent\textit{Results.} The leave-one-trial-out two-parameter map achieved a pooled RMSE of
21.78~N$\cdot$m, and the scale-only map 21.81~N$\cdot$m. For comparison, on the same held-out
frames the published correction as implemented in the engine achieves 24.53~N$\cdot$m, and the
15-feature model retrained on the same splits achieves 21.96~N$\cdot$m. The fitted coefficients
were $\alpha$ = 0.0523 $\pm$ 0.0020 and $\beta$ = 3.13 $\pm$ 0.19~N$\cdot$m across folds. A
single scalar therefore matches a 358-trial, 15-feature training procedure and exceeds the
accuracy of the correction that was actually deployed.

\noindent\textit{On the stability of the scale.} Fitting the slope separately on each trial
gives a much more dispersed estimate (mean 0.211, standard deviation 0.263, coefficient of
variation 124.7\%, range $-$0.198 to 0.971). This dispersion should not be read as evidence
that the true scale varies across trials. At a within-trial correlation of about 0.2 the
per-trial slope is an ill-conditioned estimator, and its spread reflects estimation noise; the
leave-one-trial-out result, in which the scale is estimated from 96 trials and applied to the
97th, is the appropriate evidence about transferability. By that criterion one scale suffices
within a session, and the dispersion of the per-trial estimate is a property of the estimator
rather than of the subject.

\noindent\textit{Caveats.} Two limits attach to this analysis. The calibration used
inverse-dynamics reference moments, so it establishes the sufficiency and stability of one
scalar, not a protocol that dispenses with a laboratory reference; the deployment question is
how to obtain the scalar from a known external load, a sparse dynamometry subsample or a
population prior. And the comparison is within one session, so between-session drift, which any
longitudinal use would require, remains untested.
"""

t = t.replace("\\end{document}", BLOCK + "\n\\end{document}")
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("supplementary updated")
