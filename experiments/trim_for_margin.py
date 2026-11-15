# -*- coding: utf-8 -*-
"""
Trim §4.6 Additional Limitations (~180 words) to restore word-count headroom.

All cuts remove material that is duplicated verbatim in the supplementary
material (S2 implementation inconsistency, S3 extraction fidelity) or in Methods,
so no disclosure is lost from the submission as a whole.
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_margin_trim")

EDITS = [
    # 1. para 1: tighten the three enumerated points
    ("Third, this feasibility assessment is retrospective and cross-sectional, providing no "
     "information about the pipeline's sensitivity to within-subject change over time or its "
     "responsiveness to rehabilitation interventions. Fourth, the Tier~3 comparison is based on a "
     "healthy reference subject; the pipeline has not been tested in patients with clinically "
     "confirmed strength deficits, and the normative mapping assumes that strength-index scaling "
     "is appropriate across heterogeneous clinical populations. Fifth, the pipeline operates on "
     "sagittal-plane kinematics from marker-based motion capture, so extension to frontal-plane "
     "moments or markerless pose estimation remains to be demonstrated.",
     "Third, this feasibility assessment is retrospective and cross-sectional, so it says nothing "
     "about sensitivity to within-subject change or responsiveness to rehabilitation. Fourth, the "
     "Tier~3 comparison rests on a healthy reference subject; the pipeline has not been tested in "
     "patients with confirmed strength deficits, and the normative mapping assumes that "
     "strength-index scaling transfers across heterogeneous clinical populations. Fifth, only "
     "sagittal-plane kinematics from marker-based capture were used, so frontal-plane moments and "
     "markerless pose estimation remain to be demonstrated.",
     "para 1"),

    # 2. para 2: compress the verification sentence; drop the sentence duplicated in S3
    ("We verified that the reference series were extracted without alteration and that both the "
     "joint angles and the moment magnitudes are physiologically plausible, and we re-derived the "
     "joint kinematics independently from the raw marker trajectories, reproducing the reference "
     "knee angle to within 2.21$^{\\circ}$ RMSE.",
     "We verified the extraction chain against the source files and re-derived the joint "
     "kinematics independently from the raw marker trajectories, reproducing the reference knee "
     "angle to within 2.21$^{\\circ}$ RMSE.",
     "para 2 verification"),
    (" The reference is also a regularised rather than an unregularised least-squares solution, "
     "being temporally smoothed and constrained by anthropometric priors (Supplementary Note~S1).",
     "",
     "para 2 regularisation (duplicated in S3)"),

    # 3. para 3: point at Methods instead of restating the implementation properties
    ("The implementation properties disclosed under Methods make this more than a hypothetical "
     "concern: the fallback sinusoid is applied to all frames, including swing, where the true "
     "vertical GRF is zero by definition.",
     "The implementation properties disclosed under Methods make this more than hypothetical: the "
     "fallback sinusoid is applied to every frame, including swing.",
     "para 3 properties"),

    # 4. para 4: the missing-GRF field is reported in S2/S3
    (" The per-frame \\texttt{missing\\_GRF\\_reason} field recorded zero missing-GRF frames "
     "throughout for both subjects, so the two were subject to the same mask.",
     "",
     "para 4 missing-GRF field (reported in S3)"),

    # 5. para 5: keep the disclosure, drop the detail already given in S2
    ("\\noindent\\textit{One implementation inconsistency, disclosed for completeness.} The "
     "correction model was trained on angular velocity and acceleration obtained by numerical "
     "differentiation of the raw joint-angle series, whereas at inference the engine derives them "
     "from its Kalman-smoothed series. Evaluating the same model on both feature constructions "
     "over identical frames gave held-out RMSE values of 21.885 and 21.880~N$\\cdot$m, a difference "
     "of 0.004~N$\\cdot$m. The inconsistency is therefore a code-hygiene issue rather than a source "
     "of the errors reported here, consistent with the finding that the kinematic descriptors carry "
     "little predictive weight; unifying the two paths remains a required correction in future "
     "releases.",
     "\\noindent\\textit{One implementation inconsistency, disclosed for completeness.} The "
     "correction model was trained on angular velocity and acceleration obtained by numerical "
     "differentiation of the raw joint-angle series, whereas inference derives them from the "
     "Kalman-smoothed series; on identical frames the two constructions give held-out RMSE values "
     "differing by 0.004~N$\\cdot$m. This is a code-hygiene issue rather than a source of the errors "
     "reported here, and unifying the two paths remains a required correction (Supplementary "
     "Note~S2).",
     "para 5 implementation inconsistency"),
]

print("=" * 96)
print("MARGIN TRIM — section 4.6")
print("=" * 96)
total = 0
for old, new, label in EDITS:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-42s found %d" % (label, n))
        continue
    d = len(new.split()) - len(old.split())
    total += d
    t = t.replace(old, new)
    print("  [ OK ] %-42s %+4d words" % (label, d))

MAIN.write_text(t, encoding="utf-8")
print("-" * 96)
print("  total %+d source words" % total)
