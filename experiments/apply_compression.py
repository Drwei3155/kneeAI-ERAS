# -*- coding: utf-8 -*-
"""
Apply the approved word-count compression to main.tex.

Track A: relocate six units to the supplementary material, leaving either nothing
         or a condensed statement plus a pointer in the main text.
Track B: merge/de-duplicate prose (done in a later pass).

Every edit is verified: the script reports the word delta per section and fails
loudly if a target heading or a reference string is not found exactly once.
A backup is written to main.tex.bak_before_compression.
"""
import re
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"

text = MAIN.read_text(encoding="utf-8")
orig = text
shutil.copy2(MAIN, MF / "main.tex.bak_before_compression")

HEAD = re.compile(r"\\(section|subsection|subsubsection)\*?\{((?:[^{}]|\{[^{}]*\})*)\}")


def spans(t):
    marks = [(m.start(), m.group(1), " ".join(m.group(2).split())) for m in HEAD.finditer(t)]
    out = []
    for i, (pos, lvl, title) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(t)
        out.append((title, lvl, pos, end, t[pos:end]))
    return out


def drop_section(t, title, occurrence=0):
    """Delete a whole section by heading; returns (new_text, removed_source)."""
    hits = [s for s in spans(t) if s[0] == title]
    if len(hits) <= occurrence:
        raise SystemExit("!! heading not found: %r (occurrence %d)" % (title, occurrence))
    _, _, pos, end, seg = hits[occurrence]
    return t[:pos] + t[end:], seg


def replace_section(t, title, new, occurrence=0):
    hits = [s for s in spans(t) if s[0] == title]
    if len(hits) <= occurrence:
        raise SystemExit("!! heading not found: %r" % title)
    _, _, pos, end, seg = hits[occurrence]
    return t[:pos] + new + t[end:], seg


def patch_once(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise SystemExit("!! %s: expected 1 occurrence, found %d" % (label, n))
    return t.replace(old, new)


log = []

# ---------------------------------------------------------------- Track A
# A1. §2.7 metric note -> Supplementary S6 (label removed, pointer updated below)
text, seg = drop_section(text, "Note on the Within-Trial Agreement Metric")
log.append(("Methods 2.7 Note on the Within-Trial Agreement Metric", len(seg.split()), 0))

# A2. §2.8 GRF validation methods -> Supplementary S4
text, seg = drop_section(text, "GRF Estimation Validation")
log.append(("Methods 2.8 GRF Estimation Validation", len(seg.split()), 0))

# A3. §2.9 Reproducibility -> duplicate of Supplementary S1
text, seg = drop_section(text, "Reproducibility")
log.append(("Methods 2.9 Reproducibility (duplicate of S1)", len(seg.split()), 0))

# A4. §2.11 anthropometric sensitivity methods -> Supplementary S5
text, seg = drop_section(text, "Sensitivity Analysis: Anthropometric Robustness", 0)
log.append(("Methods 2.11 Sensitivity (methods)", len(seg.split()), 0))

# A5. §3.4 anthropometric sensitivity results -> condensed + pointer
NEW_SENS = (
    "\\subsection{Sensitivity Analysis: Anthropometric Robustness}\n\n"
    "The full protocol and per-condition results of the anthropometric sensitivity analysis are "
    "reported in Supplementary Section~S5. Briefly, a $\\pm$20~kg change in body mass changed mean "
    "knee moment RMSE by 4.2~N$\\cdot$m (CV 8.3\\%) and a $\\pm$0.15~m change in height by "
    "1.8~N$\\cdot$m (CV 3.6\\%), supporting applicability of the physical model across individuals "
    "without subject-specific parameterisation.\n\n\n"
)
text, seg = replace_section(text, "Sensitivity Analysis: Anthropometric Robustness", NEW_SENS, 0)
log.append(("Results 3.4 Sensitivity (results)", len(seg.split()), len(NEW_SENS.split())))

# A6. §3.5 GRF results -> condensed (headline finding kept) + pointer
NEW_GRF = (
    "\\subsection{GRF Estimation Against Instrumented Treadmill Reference}\n"
    "\\label{sec:grfresults}\n\n"
    "Because the AddBiomechanics dataset was collected on instrumented treadmills, the measured "
    "vertical ground reaction force (GRF) is available in the \\texttt{b3d} files, allowing direct "
    "validation of the pipeline's kinematic GRF estimation; the full protocol and per-subject "
    "results are reported in Supplementary Section~S4. Briefly, the estimated mean peak vertical "
    "GRF underestimated the measured peak by approximately 8\\% in AB06 (847.5 versus 934.9~N) and "
    "13\\% in AB07 (623.2 versus 725.0~N), while the pooled frame-level correlation with the "
    "measured force was essentially zero ($r$~=~0.016 and $-$0.012, respectively; RMSE 38.7\\% and "
    "42.2\\% of body weight). The approximation is therefore a magnitude-level, not a "
    "waveform-level, representation of the loading curve: its period is fixed in frames rather than "
    "tied to the subject's gait cycle, and it never falls to zero, so stance and swing are not "
    "distinguished. This is consistent with the Tier~2 findings, and it identifies the load input "
    "as the mechanism by which trial-specific information is lost.\n\n\n"
)
text, seg = replace_section(text, "GRF Estimation Against Instrumented Treadmill Reference", NEW_GRF, 0)
log.append(("Results 3.5 GRF (results)", len(seg.split()), len(NEW_GRF.split())))

# A7. §3.6 noise robustness -> condensed + pointer to S7
NEW_NOISE = (
    "\\subsection{Markerless-Compatible Kinematic Noise Robustness}\n"
    "\\label{sec:noise}\n\n"
    "Kinematic input quality is a key consideration for eventual deployment with markerless pose "
    "estimation, which introduces substantially larger joint-angle error than optical motion "
    "capture (reported mean absolute errors of 4.0$^{\\circ}$ for the hip, 5.6$^{\\circ}$ for the "
    "knee and 7.4$^{\\circ}$ for the ankle in healthy walking; \\citealt{stenum2021twodim}). Adding "
    "controlled Gaussian noise to the input knee angle across all 97 evaluation trials produced "
    "essentially no degradation at $\\sigma = 1^{\\circ}$ ($-$0.4\\%), +3.2\\% at "
    "$\\sigma = 2^{\\circ}$, and +27.5\\% at $\\sigma = 5^{\\circ}$ (40.11~N$\\cdot$m), which "
    "remains below the uncorrected physical model baseline of 53.22~N$\\cdot$m. The pipeline "
    "therefore tolerates the 3--5$^{\\circ}$ noise typical of single-camera markerless pose "
    "estimation \\citep{stenum2021twodim, kanko2021concurrent} without exceeding the uncorrected "
    "baseline, supporting the ``markerless-compatible'' designation used here. The full procedure, "
    "the execution-mode caveat and the per-condition values are reported in Supplementary "
    "Section~S7. The pipeline is not validated on actual markerless video in the present work; "
    "that step is deliberately deferred to subsequent clinical studies.\n\n\n"
)
text, seg = replace_section(text, "Markerless-Compatible Kinematic Noise Robustness", NEW_NOISE, 0)
log.append(("Results 3.6 Noise robustness", len(seg.split()), len(NEW_NOISE.split())))

# ---------------------------------------------------------------- reference fixes
text = patch_once(text,
                  "the subject of the dedicated validation in Section~\\ref{sec:grfresults}",
                  "the subject of the dedicated validation in Supplementary Section~S4",
                  "Methods empirical-coefficients pointer")
text = patch_once(text,
                  "see also the metric note in Section~\\ref{sec:metricnote}",
                  "see Supplementary Section~S6 for the retired variance-ratio index",
                  "Statistical Analysis metric-note pointer")
text = patch_once(text,
                  "Sensitivity to 1--5$^{\\circ}$ of added kinematic noise is reported in "
                  "Section~\\ref{sec:noise}",
                  "Sensitivity to 1--5$^{\\circ}$ of added kinematic noise is reported in "
                  "Section~\\ref{sec:noise} of the main text",
                  "limitations noise pointer")
log.append(("reference fixes (3 pointers)", 0, 0))

MAIN.write_text(text, encoding="utf-8")

print("=" * 96)
print("TRACK A APPLIED")
print("=" * 96)
print("%-52s %8s %8s %8s" % ("unit", "before", "after", "delta"))
print("-" * 96)
tb = ta = 0
for name, b, a in log:
    tb += b
    ta += a
    print("%-52s %8d %8d %8d" % (name[:52], b, a, a - b))
print("-" * 96)
print("%-52s %8d %8d %8d" % ("TOTAL (approx source words)", tb, ta, ta - tb))
print()
print("chars %d -> %d" % (len(orig), len(text)))
print("backup: main.tex.bak_before_compression")
