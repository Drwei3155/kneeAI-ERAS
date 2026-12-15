# kneeAI-ERAS — paper release (v1.0-submission)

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
- experiments/bootstrap_ci.py — trial-level bootstrap 95% CIs for the Tier-2 metrics.

Python 3.8+; see `requirements.txt`.

## License

This release is distributed under the MIT License. See LICENSE.
