# -*- coding: utf-8 -*-
"""batchA_supp_bib_fig_edits.py — Batch A: supplementary / bib / figure script"""
import io

SUPP = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
BIB = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\references\library.bib"
FIGS = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\generate_all_figures.py"

# ---------- supplementary ----------
t = io.open(SUPP, encoding="utf-8").read()
reps = [
    ("\\title{\\textbf{Supplementary Material}\\\\[6pt]\n"
     "Missing Load Information Does Not Explain the Amplitude Error of Electromyography-Free Knee Moment Estimation: "
     "A Single-Subject Substitution Experiment with Seven-Subject Replication}",
     "\\title{\\textbf{Supplementary Material}}"),
    ("unless prefixed\nwith ``S''.",
     "unless prefixed\nwith ``S''. Tables S1--S3 accompany Sections S10--S12."),
    ("a difference of 0.004~N$\\cdot$m",
     "a difference of 0.005~N$\\cdot$m"),
    ("The reference is therefore\n"
     "a regularised rather than a least-squares-optimal solution, which is expected because it is\n"
     "smoothed temporally and constrained by anthropometric priors.",
     "The reference is therefore\n"
     "a regularised rather than a least-squares-optimal solution, which is expected because it is\n"
     "smoothed temporally and constrained by anthropometric priors.\n\n"
     "\\noindent\\textit{Sensitivity to the peak-moment filter.} Re-running the AB06 evaluation without\n"
     "the peak $<$150~N$\\cdot$m filter (all 110 candidate trials) gave pooled RMSE of 52.95~N$\\cdot$m\n"
     "for the physical model and 26.94~N$\\cdot$m for the corrected model, with per-trial means of 53.72\n"
     "and 27.52~N$\\cdot$m (script \\texttt{experiments/sensitivity\\_peak\\_filter.py}; output\n"
     "\\texttt{experiments/results/sensitivity\\_peak\\_filter.json})."),
]
for old, new in reps:
    c = t.count(old)
    print("SUPP", c, "|", old[:60].replace("\n", " "))
    assert c == 1, old[:80]
    t = t.replace(old, new)
io.open(SUPP, "w", encoding="utf-8", newline="\n").write(t)

# ---------- bib ----------
b = io.open(BIB, encoding="utf-8").read()
reps = [
    ("{Concurrent Assessment of Gait Kinematics Using Markerless and\n             Marker-Based Motion Capture}",
     "{Concurrent Assessment of Gait Kinematics Using Marker-Based and\n             Markerless Motion Capture}"),
    ("{A Three-Dimensional Lower Limb Musculoskeletal Model for",
     "{A {3D} Lower Limb Musculoskeletal Model for"),
    ("{OpenCap} Monocular: 3D Human Kinematics and Musculoskeletal",
     "{OpenCap} Monocular: {3D} Human Kinematics and Musculoskeletal"),
]
for old, new in reps:
    c = b.count(old)
    print("BIB", c, "|", old[:60].replace("\n", " "))
    assert c == 1, old[:80]
    b = b.replace(old, new)
io.open(BIB, "w", encoding="utf-8", newline="\n").write(b)

# ---------- figure script: drop p from scatter inset ----------
f = io.open(FIGS, encoding="utf-8").read()
old = "f'r = {r_val:.3f} (p < 0.001)\\n'"
new = "f'r = {r_val:.3f}\\n'"
print("FIGS", f.count(old))
assert f.count(old) == 1
io.open(FIGS, "w", encoding="utf-8", newline="\n").write(f.replace(old, new))
print("done")
