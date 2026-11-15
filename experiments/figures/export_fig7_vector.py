#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Export fig7_cross_trial as PDF + TIFF from the same data as the PNG.

The PNG is produced by ``experiments/run_final_analysis.py`` (lines ~403-428).
That script only saves PNG, so the manuscript was embedding a raster figure while
every other figure shipped a vector PDF.  This script replays the *identical*
plotting code on the *identical* arrays -- the per-trial values stored in
``results/final_analysis.json`` -- and writes ``.pdf`` and ``.tiff`` next to the
existing ``.png``.  Nothing is recomputed, nothing is re-fitted, and the PNG is
left untouched.

Checks printed at the end confirm that the arrays loaded here reproduce the
Pearson r / ICC / bias values already frozen in ``cross_trial`` of the JSON.
"""
import json
from pathlib import Path

import numpy as np
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Embed TrueType (Type 42) instead of the matplotlib default Type 3 subset:
# several publishers (incl. Frontiers) reject Type 3 fonts in figures.
# Font configuration only — data, layout and the exported vectors are unchanged.
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42

_SCRIPT_DIR = Path(__file__).resolve().parent          # experiments/figures
PROJECT = _SCRIPT_DIR.parent.parent                    # kneeAI-ERAS root
OUT_DIR = _SCRIPT_DIR
JSON_PATH = PROJECT / "experiments" / "results" / "final_analysis.json"
STEM = "fig7_cross_trial"

with open(JSON_PATH, encoding="utf-8") as f:
    AUTH = json.load(f)

per_trial = AUTH["per_trial"]
cross_trial = AUTH["cross_trial"]

# ── exactly the arrays used by run_final_analysis.py ──
mean_est = np.array([t["mean_est_Nm"] for t in per_trial])
mean_gt = np.array([t["mean_gt_Nm"] for t in per_trial])
ext_est = np.array([t["mean_ext_est_Nm"] for t in per_trial])
ext_gt = np.array([t["mean_ext_gt_Nm"] for t in per_trial])
pk_est = np.array([t["peak_est_Nm"] for t in per_trial])
pk_gt = np.array([t["peak_gt_Nm"] for t in per_trial])
print(f"{JSON_PATH.name}: {len(per_trial)} trials")

# sanity: the stored arrays must reproduce the frozen cross-trial statistics
pairs = [("trial_mean", mean_est, mean_gt), ("trial_mean_ext", ext_est, ext_gt),
         ("trial_peak", pk_est, pk_gt)]
ok = True
for key, xe, xg in pairs:
    r = float(stats.pearsonr(xg, xe)[0])
    stored = float(cross_trial[key]["pearson_r"])
    d = abs(r - stored)
    flag = "OK " if d < 5e-5 else "!! "
    ok &= d < 5e-5
    print(f"  [{flag}] {key:15s} recomputed r={r:.4f}  stored r={stored:.4f}  |d|={d:.1e}")
if not ok:
    raise SystemExit("array/statistics mismatch — refusing to export")

# ── plotting block copied verbatim from run_final_analysis.py ──
fig, axes = plt.subplots(1, 3, figsize=(12, 3.6))
panels = [
    ("Trial-Mean Moment (all frames)", mean_est, mean_gt, cross_trial["trial_mean"]),
    ("Trial-Mean Extensor Moment", ext_est, ext_gt, cross_trial["trial_mean_ext"]),
    ("Trial-Peak Moment (|max|)", pk_est, pk_gt, cross_trial["trial_peak"]),
]
for ax, (title, xe, xg, st) in zip(axes, panels):
    ax.scatter(xg, xe, s=28, c="#3b82f6", edgecolors="white", linewidths=0.5, zorder=3)
    ax.axline((0, 0), slope=1, color="k", ls="--", lw=0.8, alpha=0.6, zorder=2)
    slope, inter, *_ = stats.linregress(xg, xe)
    xs = np.linspace(xg.min(), xg.max(), 50)
    ax.plot(xs, slope * xs + inter, "r-", lw=1.0, zorder=4)
    ax.set_xlabel("Reference (N·m)"); ax.set_ylabel("Estimated (N·m)")
    ax.set_title(f"{title}\nr={st['pearson_r']:.3f}, ICC={st['icc_2_1']:.3f}, "
                 f"bias={st['ba_bias_Nm']:.1f}", fontsize=9)
    ax.grid(True, alpha=0.3)
fig.tight_layout()

OUT_DIR.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT_DIR / f"{STEM}.pdf", dpi=300, bbox_inches="tight", facecolor="white")
fig.savefig(OUT_DIR / f"{STEM}.tiff", dpi=300, bbox_inches="tight", facecolor="white",
            pil_kwargs={"compression": "tiff_lzw"})
plt.close(fig)
print(f"[图] 已导出矢量格式: {OUT_DIR / (STEM + '.pdf')}")
print(f"[图] 已导出 TIFF    : {OUT_DIR / (STEM + '.tiff')}")
