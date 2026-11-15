# -*- coding: utf-8 -*-
"""build_release.py — 构建干净的公开代码发布目录（排除临床 App/患者数据库/大体积 trial CSV）"""
import os
import shutil

SRC = r"E:\muscle\ke9.0\kneeAI-ERAS"
DST = r"E:\muscle\ke9.0\kneeAI-ERAS-release"

SKIP_DIRS = {"__pycache__", ".idea", ".git", "run_addbiomech", "archive",
             "_loso_models", "_tmp_retrain", "paper-references"}
SKIP_SUFFIX = (".bak", ".pyc", ".pyo", ".aux", ".out", ".blg", ".log", ".toc",
               ".fls", ".synctex.gz")

if os.path.isdir(DST):
    shutil.rmtree(DST)
os.makedirs(DST, exist_ok=True)


def copy_tree(rel, keep=None):
    s = os.path.join(SRC, rel)
    d = os.path.join(DST, rel)
    for root, dirs, files in os.walk(s):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        relroot = os.path.relpath(root, s)
        target = os.path.join(d, relroot) if relroot != "." else d
        os.makedirs(target, exist_ok=True)
        for f in files:
            if f.endswith(SKIP_SUFFIX):
                continue
            if keep and not keep(f):
                continue
            shutil.copy2(os.path.join(root, f), os.path.join(target, f))


# core code + engine models + utils
copy_tree("core")
copy_tree("utils")

# experiments: scripts/docs at top level
os.makedirs(os.path.join(DST, "experiments"), exist_ok=True)
for f in os.listdir(os.path.join(SRC, "experiments")):
    p = os.path.join(SRC, "experiments", f)
    if os.path.isfile(p) and f.endswith((".py", ".md", ".sh", ".txt")):
        if f.endswith(SKIP_SUFFIX) or f.startswith("_"):
            continue
        shutil.copy2(p, os.path.join(DST, "experiments", f))

# results: JSON/MD + measured GRF npz only
res_src = os.path.join(SRC, "experiments", "results")
res_dst = os.path.join(DST, "experiments", "results")
for root, dirs, files in os.walk(res_src):
    dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
    relroot = os.path.relpath(root, res_src)
    target = os.path.join(res_dst, relroot) if relroot != "." else res_dst
    os.makedirs(target, exist_ok=True)
    for f in files:
        if f.endswith((".json", ".md")) or f == "measured_grf_ab06.npz":
            shutil.copy2(os.path.join(root, f), os.path.join(target, f))

# figures (rendered + generation scripts)
copy_tree("experiments/figures")

# requirements + bibliography
for rel in ["requirements.txt", "experiments/manuscript_frontiers/references/library.bib"]:
    s = os.path.join(SRC, rel)
    if os.path.isfile(s):
        d = os.path.join(DST, rel if rel == "requirements.txt" else "references/library.bib")
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)

# release README
readme = """# kneeAI-ERAS — paper release (v1.0-submission)

Code, analysis scripts, summary results and figure-generation scripts for the manuscript:

> **Missing Load Information Does Not Explain the Amplitude Error of Electromyography-Free Knee Moment Estimation:
> A Single-Subject Substitution Experiment with Seven-Subject Replication**

## Contents

- `core/` — BiomechEngine (Hill-type sagittal-plane knee moment model) and the frozen GBM correction models
  (`core/models/gbm_correction_heldout.pkl`).
- `utils/` — shared constants/geometry/signal helpers imported by `core/`.
- `experiments/*.py` — analysis scripts: extraction, Tier 1–3 validation, figure generation,
  ablation, load substitution, calibration, LOSO/transfer, and the verification scripts cited in the paper.
- `experiments/results/` — summary JSONs and per-trial validation metrics used in the manuscript
  (the processed trial time series are not included; they are regenerated from the public AddBiomechanics data
  with `extract_all_ab06_trials.py` / `extract_ab07_walking_trials.py`).
- `experiments/figures/` — final figures (PNG/PDF/TIFF, 300 dpi) and their generation scripts.
- `experiments/reproduce.md` — step-by-step reproduction guide.
- `references/library.bib` — bibliography used by the manuscript.

## Data

The kinematic and inverse dynamics reference data are publicly available from AddBiomechanics
(https://addbiomechanics.org), including the Camargo et al. (2021) dataset used here.
No patient or clinical data are included in this repository.

## Reproduction

See `experiments/reproduce.md`. The main entry points are:

- `experiments/train_correction_model.py` — train the GBM correction model;
- `experiments/run_final_analysis.py` — Tier 2–3 analysis on held-out splits 0–1;
- `experiments/evaluate_all_subjects.py` — seven-subject replication;
- `experiments/oracle_grf_experiment.py` — load substitution;
- `experiments/ablation_calibration_route.py` — single-scalar calibration;
- `experiments/sensitivity_peak_filter.py` — sensitivity to the peak-moment filter.

Python 3.8+; see `requirements.txt`.

## License

The authors have not yet selected a license for this release. Until a license is added, all rights are reserved.
"""
with open(os.path.join(DST, "README.md"), "w", encoding="utf-8") as f:
    f.write(readme)

# size report
tot = 0
n = 0
for root, dirs, files in os.walk(DST):
    for f in files:
        tot += os.path.getsize(os.path.join(root, f))
        n += 1
print("release files:", n, "size: %.1f MB" % (tot / 1e6))
