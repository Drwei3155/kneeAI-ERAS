# kneeAI-ERAS v7.1 Pro -- Experiments

> Biomechanical pipeline validation for knee muscle strength estimation
> Target: Frontiers in Bioengineering and Biotechnology (IF 4.3)

---

## Quick Links

| Document | Path | Status |
|----------|------|--------|
| Manuscript | [manuscript_frontiers/main.tex](manuscript_frontiers/main.tex) | ✅ v1.0 Draft |
| Writing Guide | [PAPER_GUIDE.md](PAPER_GUIDE.md) | ✅ Complete |
| Experiment Log | [experiment_log.md](experiment_log.md) | ✅ Current |
| References | [manuscript_frontiers/references/library.bib](manuscript_frontiers/references/library.bib) | ✅ |

---

## Validation Summary

`
Three-Tier Validation Framework

Tier 1: Kinematic Processing Fidelity
  Input: OpenSim IK joint angles (AB06, 208 trials, 96,107 frames)
  Pipeline: Savitzky-Golay smoothing + Kalman + normalization
  Result: RMSE < 0.3°, ICC ≈ 1.000 ✅

Tier 2: Torque Waveform Validation
  Input: Hill-type model + GBM correction (AB06, 97 walking trials)
  Reference: Inverse dynamics (49,002 frames)
  Result: RMSE = 26.78 N·m, WAI = 0.993, r = 0.226 ✅

Tier 3: Clinical Face Validity
  Input: Derived strength indices (Quad 44.3, Ham 42.2, Composite 42.2)
  Reference: Liu 2025 Chinese normative database (n=2,208)
  Result: P95.4 (Liu 2025, n=2,208) ✅ Complete
`

---

## Directory Structure

`
experiments/
├── manuscript_frontiers/    # LaTeX manuscript + references
│   ├── main.tex             # Manuscript (v1.0 draft)
│   └── references/
│       └── library.bib      # PubMed bibliography
├── figures/                 # Generated figures (8 PNG) & tables
│   ├── fig1_pipeline.png
│   ├── fig1_tier1_kinematic.png
│   ├── fig2_torque_timeseries.png
│   ├── fig3_scatter.png
│   ├── fig4_bland_altman.png
│   ├── fig5_distributions.png
│   ├── fig6_tier3_normative.png
│   ├── fig7_cross_trial.png
│   └── table1_metrics.tex
├── results/                 # Validation results & raw data
│   ├── tier1_kinematic_validation.json
│   ├── run_addbiomech_clean/
│   ├── run_addbiomech/
│   ├── pipeline_output/
│   └── analysis/
├── run_tier1_validation.py  # Tier 1 validation script
├── generate_all_figures.py   # Figure generation script
├── PAPER_GUIDE.md            # Complete writing guide
├── experiment_log.md         # Run history
└── README.md                 # This file
`

---

## Key Results

### Tier 1: Kinematic Fidelity

| Joint | RMSE (°) | ICC(2,1) | r | Frames <0.5° |
|-------|----------|----------|---|-------------|
| Knee | 0.12±0.11 | ≈1.000 | 0.9999 | 99.1% |
| Ankle | 0.22±0.13 | ≈1.000 | 0.9994 | 95.9% |
| Hip | 0.21±0.30 | ≈1.000 | 0.9981 | 98.2% |

### Tier 2: Torque Waveform (97 trials)

| Metric | GBM Corrected | Uncorrected |
|--------|---------------|-------------|
| RMSE | 26.78±7.38 N·m | 53.22±15.53 N·m |
| WAI | 0.993±0.005 | — |
| Pearson r | 0.226±0.208 | 0.283 |
| Peak (est vs ref) | 55.9 vs 75.9 N·m | 142.3 vs 75.9 N·m |

### Tier 3: Clinical Norms (Liu 2025, n=2,208)

| Metric | Value | Norm (Male 20-40) | Result |
|--------|-------|-------------------|--------|
| Specific Torque | 3.20 N·m/kg | 2.39 ± 0.482 | P95.4 |
| z-score | +1.68 | -- | Above avg |
| Walking Composite | 42.2/100 | -- | Submaximal |

---

## Next Steps

1. Language polish (Grammarly/DeepL)
3. Fill author metadata in main.tex
4. Verify bibliography citations
5. Draft cover letter
6. Submit to Frontiers in Bioengineering and Biotechnology

---

## Environment

- Python 3.8 (.venv)
- NumPy, SciPy, pandas, scikit-learn, matplotlib, pingouin
- OpenSim reference kinematics via AddBiomechanics
