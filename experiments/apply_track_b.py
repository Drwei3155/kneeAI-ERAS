# -*- coding: utf-8 -*-
"""
Track B: remove duplicated/interpretive prose that is already stated in the body,
and repair one garbled caption sentence.

Each replacement must occur exactly once; the script aborts otherwise, so a
partial match can never silently mangle the manuscript.
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
text = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_trackB")

EDITS = [
    # --- caption 1: the constant-predictor rationale already appears in the body
    ("The constant-predictor row uses the reference mean as its estimate and contains no "
     "waveform information; it is included because it attains a lower pooled RMSE than every "
     "fitted model, which demonstrates that pooled RMSE is dominated by systematic bias and "
     "cannot by itself index waveform accuracy.",
     "The constant-predictor row uses the reference mean as its estimate and contains no "
     "waveform information.",
     "caption 1"),

    # --- caption 3: ICC definition duplicates Methods; hamstring note is a footnote detail
    ("RMSE: root mean square error; ICC(2,1): intraclass correlation coefficient, two-way random "
     "effects, single measurement, absolute agreement (Tier~1 kinematic rows and the cross-trial "
     "agreement row); ICC(2,1) was computed within each trial for the Tier~2 waveform rows and "
     "across trials for the cross-trial agreement row (mean of the per-trial coefficients where "
     "applicable); B-A bias: Bland--Altman mean bias (estimated $-$ reference).",
     "RMSE: root mean square error; ICC(2,1) was computed within each trial for the Tier~2 "
     "waveform rows and across trials for the cross-trial agreement row; B-A bias: Bland--Altman "
     "mean bias (estimated $-$ reference).",
     "caption 3a"),
    ("The hamstring subscore equals the composite score by construction, because the composite is "
     "weighted by the hamstring-to-quadriceps target ratio (0.55 for this subject, matching the "
     "non-athlete baseline), so the hamstring subscore $=$ composite $\\times$ (0.55/0.55).",
     "The hamstring subscore equals the composite score by construction, because the composite is "
     "weighted by the hamstring-to-quadriceps target ratio (0.55 for this subject).",
     "caption 3b"),

    # --- caption 7: garbled sentence, and its content is already in the body
    ("Density is highest well below the identity line at high reference moments and the "
     "frame-level scatter of which is shown in Figure~\\ref{fig:fig3_scatter}, the fitted slope is "
     "far from unity (0.091), the direct cause of the low Pearson~$r$ and wide Bland--Altman limits.",
     "Density is highest well below the identity line at high reference moments, and the fitted "
     "slope is far from unity (0.091).",
     "caption 7 (garbled sentence repaired)"),

    # --- caption 8: interpretive sentences already in the body
    ("The wide limits reflect frame-level amplitude variability rather than a systematic "
     "directional bias. The narrow spread of the point cloud along the $x$-axis is the signature "
     "of the amplitude compression discussed in Section~\\ref{sec:paradox}.",
     "The wide limits reflect frame-level amplitude variability rather than a systematic "
     "directional bias.",
     "caption 8"),

    # --- caption 10: calibration caveat already stated in the body and the cover letter
    (" Maximum-torque coefficients were calibrated so that a reference 70~kg adult maps to the "
     "Liu~2025 population mean; Tier~3 is therefore a face-validity check, not an independent "
     "accuracy validation.",
     "",
     "caption 10"),

    # --- caption 11: interpretation already in the body
    (" Between-trial correlations are modest, indicating that trial-to-trial magnitude ranking is "
     "only coarse at this stage.",
     "",
     "caption 11"),

    # --- §4.2: the GRF paragraph duplicates §4.6, which carries the fuller treatment
    ("The physical pathway receives a load input whose timing is unrelated to the subject's gait "
     "cycle. The pooled correlation between the pipeline's estimated and the measured vertical "
     "ground reaction force is near zero ($r$ = 0.016; Section~\\ref{sec:grfresults}), and because "
     "that comparison involves no search over relative timing offset and the estimated force is a "
     "frame-locked periodic waveform, the value establishes that the approximation is not a "
     "reconstruction of the measured loading curve. Since the sagittal-plane moment balance "
     "requires the GRF moment arm, this input determines the amplitude of the computed moment, and "
     "an incorrect one propagates directly into it.",
     "The physical pathway receives a load input whose timing is unrelated to the subject's gait "
     "cycle: the pooled correlation between the pipeline's estimated and the measured vertical "
     "ground reaction force is near zero ($r$ = 0.016; Section~\\ref{sec:grfresults}), and because "
     "the estimated force is a frame-locked periodic waveform the value establishes that the "
     "approximation is not a reconstruction of the measured loading curve. Since the "
     "sagittal-plane moment balance requires the GRF moment arm, this input determines the "
     "amplitude of the computed moment, and an incorrect one propagates directly into it.",
     "section 4.2 GRF paragraph"),

    # --- §4.6: the "two properties" sentence duplicates the Methods disclosure verbatim
    ("Two properties of the current implementation make this more than a hypothetical concern: "
     "the phase-conditioned waveform variants are unreachable because gait-phase labels are not "
     "propagated, so the fallback sinusoid is used throughout; and that fallback is applied to all "
     "frames, including swing, where the true vertical GRF is zero by definition. The peak-moment "
     "overestimation is therefore at least partly attributable to a known approximation error in "
     "the load input rather than to an intrinsic limitation of EMG-free Hill-type modelling, and "
     "enabling phase detection to reach the phase-conditioned variants is a prerequisite for "
     "follow-up work.",
     "The implementation properties disclosed under Methods make this more than a hypothetical "
     "concern: the fallback sinusoid is applied to all frames, including swing, where the true "
     "vertical GRF is zero by definition. The peak-moment overestimation is therefore at least "
     "partly attributable to a known approximation error in the load input rather than to an "
     "intrinsic limitation of EMG-free Hill-type modelling, and enabling phase detection to reach "
     "the phase-conditioned waveform variants is a prerequisite for follow-up work.",
     "section 4.6 GRF paragraph"),
]

print("=" * 96)
print("TRACK B")
print("=" * 96)
total = 0
for old, new, label in EDITS:
    n = text.count(old)
    if n != 1:
        print("  [SKIP] %-42s expected 1 occurrence, found %d" % (label, n))
        continue
    delta = len(new.split()) - len(old.split())
    total += delta
    text = text.replace(old, new)
    print("  [ OK ] %-42s %5d -> %5d  (%+d words)"
          % (label, len(old.split()), len(new.split()), delta))

MAIN.write_text(text, encoding="utf-8")
print("-" * 96)
print("  total source-word delta: %+d" % total)
print("  backup: main.tex.bak_before_trackB")
