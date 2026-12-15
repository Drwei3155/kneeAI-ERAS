# -*- coding: utf-8 -*-
"""Trial-level bootstrap 95% CIs for AB06 Tier-2 metrics.

Reads experiments/results/per_trial_icc21.json and writes
experiments/results/bootstrap_ci.json. Deterministic (seed 42; 10,000 resamples).
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "results", "per_trial_icc21.json")
OUT = os.path.join(HERE, "results", "bootstrap_ci.json")

with open(SRC, encoding="utf-8") as fh:
    d = json.load(fh)

pt = d["per_trial"]
n = len(pt)
rmse = np.array([x["rmse"] for x in pt], dtype=float)
icc = np.array([x["icc21"] for x in pt], dtype=float)
nf = np.array([x["n_frames"] for x in pt], dtype=float)
r = np.array([x["pearson_r"] for x in pt], dtype=float)

sse = float(np.sum(rmse ** 2 * nf))
pooled = float(np.sqrt(sse / np.sum(nf)))

rng = np.random.default_rng(42)
B = 10000
idx = rng.integers(0, n, size=(B, n))
rm = rmse[idx].mean(axis=1)
ic = icc[idx].mean(axis=1)
pooled_b = np.sqrt((rmse[idx] ** 2 * nf[idx]).sum(axis=1) / nf[idx].sum(axis=1))
r_b = r[idx].mean(axis=1)

def ci(a):
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]

out = {
    "description": "Trial-level bootstrap 95% percentile CIs for AB06 held-out Tier-2 metrics",
    "source": "results/per_trial_icc21.json",
    "n_trials": n,
    "n_frames": int(np.sum(nf)),
    "n_boot": B,
    "seed": 42,
    "mean_per_trial_rmse_Nm": {"mean": float(rmse.mean()), "sd": float(rmse.std(ddof=1)), "ci95": ci(rm)},
    "mean_within_trial_icc21": {"mean": float(icc.mean()), "sd": float(icc.std(ddof=1)), "ci95": ci(ic)},
    "pooled_frame_rmse_Nm": {"value": pooled, "ci95": ci(pooled_b)},
    "mean_per_trial_pearson_r": {"mean": float(r.mean()), "sd": float(r.std(ddof=1)), "ci95": ci(r_b)},
}

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=2, ensure_ascii=False)
print(json.dumps(out, indent=2, ensure_ascii=False))
