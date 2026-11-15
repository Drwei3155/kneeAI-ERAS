#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fig. 8 — seven-subject summary of pooled frame-level RMSE.

Data source (single, no hard-coded numbers):
    experiments/results/per_subject_evaluation_true_demographics.json
    -> comparison_table[].{subject, pooled_rmse_phys, pooled_rmse_gbm, const_rmse}

Three bars per subject:
    uncorrected physical model | +GBM correction (frozen, AB06-trained) | constant predictor

Outputs:
    experiments/figures/fig8_seven_subject_summary.pdf
    experiments/figures/fig8_seven_subject_summary.png
    experiments/figures/fig8_seven_subject_summary.tiff   (Frontiers submission copy)

The script also re-derives the two claims used in the caption and asserts them,
so the caption cannot drift away from the JSON:
    * correction lowers pooled RMSE in 7/7 subjects (mean reduction printed)
    * constant predictor is lower than the corrected output in 6/7, exception AB10
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

# ── paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent          # .../experiments
PROJECT = SCRIPT_DIR.parent                            # .../kneeAI-ERAS
JSON_PATH = SCRIPT_DIR / "results" / "per_subject_evaluation_true_demographics.json"
OUT_DIR = SCRIPT_DIR / "figures"
STEM = "fig8_seven_subject_summary"

SUBJECT_ORDER = ["AB06", "AB07", "AB09", "AB10", "AB11", "AB12", "AB13"]

# ── load authoritative numbers ────────────────────────────────────────────────
with open(JSON_PATH, encoding="utf-8") as f:
    DATA = json.load(f)

rows = {r["subject"]: r for r in DATA["comparison_table"]}
missing = [s for s in SUBJECT_ORDER if s not in rows]
if missing:
    sys.exit("comparison_table is missing subjects: %s" % missing)

phys = np.array([rows[s]["pooled_rmse_phys"] for s in SUBJECT_ORDER], float)
gbm = np.array([rows[s]["pooled_rmse_gbm"] for s in SUBJECT_ORDER], float)
const = np.array([rows[s]["const_rmse"] for s in SUBJECT_ORDER], float)

print("subject   pooled_rmse_phys   pooled_rmse_gbm   const_rmse")
for s, a, b, c in zip(SUBJECT_ORDER, phys, gbm, const):
    print("%-8s %17.4f %17.4f %12.4f" % (s, a, b, c))

# ── claims that the caption will make (asserted, not assumed) ─────────────────
n_all = int(np.sum(gbm < phys))
reductions = 100.0 * (1.0 - gbm / phys)
mean_reduction = float(np.mean(reductions))
const_wins = [s for s, b, c in zip(SUBJECT_ORDER, gbm, const) if c < b]
print("\ncorrection lower than uncorrected in %d/7 subjects" % n_all)
print("mean pooled-RMSE reduction: %.2f%%" % mean_reduction)
print("constant predictor lower than corrected output in %d/7: %s"
      % (len(const_wins), ", ".join(const_wins)))
print("exceptions (constant NOT lower): %s"
      % ", ".join(s for s in SUBJECT_ORDER if s not in const_wins))

assert n_all == 7, "caption claims 7/7; data say %d/7" % n_all
assert len(const_wins) == 6, "caption claims 6/7; data say %d/7" % len(const_wins)
assert sorted(set(SUBJECT_ORDER) - set(const_wins)) == ["AB10"], \
    "caption claims AB10 is the sole exception"
assert round(mean_reduction, 1) == 51.7, \
    "caption claims 51.7%%; data give %.2f%%" % mean_reduction

# ── style: identical to generate_all_figures.py / generate_fig6_tier3.py ─────
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "lines.linewidth": 1.5,
    "axes.linewidth": 0.8,
})
# Embed TrueType (Type 42) instead of the matplotlib default Type 3 subset:
# several publishers (incl. Frontiers) reject Type 3 fonts in figures.
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42

# ── plot ──────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(7.0, 4.0))

x = np.arange(len(SUBJECT_ORDER))
width = 0.26
c_phys, c_gbm, c_const = "#bdbdbd", "#2171b5", "#d94801"

b1 = ax.bar(x - width, phys, width, color=c_phys, edgecolor="black",
            linewidth=0.4, label="Uncorrected physical model", zorder=3)
b2 = ax.bar(x, gbm, width, color=c_gbm, edgecolor="black",
            linewidth=0.4, label="+GBM correction (frozen, AB06-trained)", zorder=3)
b3 = ax.bar(x + width, const, width, color=c_const, edgecolor="black",
            linewidth=0.4, label="Constant predictor (reference mean)", zorder=3)

for bars in (b1, b2, b3):
    for rect in bars:
        h = rect.get_height()
        ax.annotate("%.1f" % h, xy=(rect.get_x() + rect.get_width() / 2.0, h),
                    xytext=(0, 1.6), textcoords="offset points",
                    ha="center", va="bottom", fontsize=6.5, rotation=0)

ax.set_xticks(x)
ax.set_xticklabels(SUBJECT_ORDER)
ax.set_xlabel("Subject")
ax.set_ylabel("Pooled frame-level RMSE (N$\\cdot$m)")
ax.set_xlim(-0.55, len(SUBJECT_ORDER) - 0.45)
ax.set_ylim(0, float(phys.max()) * 1.16)

# y-only grid, light grey, behind the bars
ax.yaxis.grid(True, color="#dddddd", linewidth=0.6, zorder=0)
ax.xaxis.grid(False)
ax.set_axisbelow(True)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)

ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.13), ncol=3,
          frameon=False, handlelength=1.4, columnspacing=1.2)

fig.tight_layout()

# ── save (PDF for LaTeX, PNG preview, TIFF for the journal) ──────────────────
OUT_DIR.mkdir(parents=True, exist_ok=True)
for ext in ("pdf", "png", "tiff"):
    kwargs = {"dpi": 300, "bbox_inches": "tight", "facecolor": "white"}
    if ext == "tiff":
        kwargs["pil_kwargs"] = {"compression": "tiff_lzw"}
    fig.savefig(OUT_DIR / ("%s.%s" % (STEM, ext)), **kwargs)
plt.close(fig)

for ext in ("pdf", "png", "tiff"):
    p = OUT_DIR / ("%s.%s" % (STEM, ext))
    print("saved: %s (%.1f kB)" % (p, p.stat().st_size / 1024.0))
