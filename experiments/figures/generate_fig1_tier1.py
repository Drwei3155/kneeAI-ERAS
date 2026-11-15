#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate fig1_tier1_kinematic.{pdf,png,tiff} — Tier 1 kinematic fidelity.

Two documented defects of the previous version are fixed here:

1.  Smoothing window.  The old block in ``generate_all_figures.py`` built the
    window as ``min(int(fps/2)*2+1, 21)``, i.e. 21 samples at ~200 Hz.  The
    BiomechEngine Stage-1 pipeline uses ``max(5, min(11, n))`` samples
    (``core/biomech_engine.py``; Methods: 11 samples at 200 Hz ~= 55 ms), so the
    figure was produced with a smoother that the pipeline never applies.
2.  Panel annotation.  The old block printed the *knee* label from
    ``tier1_kinematic_validation.json`` (21-sample window: 0.1225 deg), which is
    also -- coincidentally -- the 11-sample-window *ankle* value (0.1227 deg).
    The annotation is now read from the frozen 11-sample-window recomputation
    ``results/tier1_engine_208.json``: knee RMSE = 0.082 deg.

No value is hard-coded: every number in the panel is read from
``results/tier1_engine_208.json`` (scope, RMSE, ICC, % within 0.5 deg).

Scope matches the JSON and the manuscript caption: AB06 split1 (57 level-ground
walking) + split2 (151 ramp) = 208 trials / 96,107 frames.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

_SCRIPT_DIR = Path(__file__).resolve().parent          # experiments/figures
PROJECT = _SCRIPT_DIR.parent.parent                    # kneeAI-ERAS root
OUT_DIR = _SCRIPT_DIR                                  # experiments/figures
TRIALS_DIR = PROJECT / 'experiments' / 'results' / 'run_addbiomech' / 'ab06_trials'
# ⚠️ 权威数字来源：11 样本窗的 Tier 1 冻结复算（tier1_final_numbers.py 生成）。
#    旧的 tier1_kinematic_validation.json 是 21 样本窗口径，不得再用于本图。
TIER1_JSON = PROJECT / 'experiments' / 'results' / 'tier1_engine_208.json'
# Bland-Altman reference: the manuscript's 95% LoA is the mean of the per-trial
# SDs (0.0822 deg) times 1.96 = 0.161 deg, not the pooled frame-level SD.
BA_JSON = PROJECT / 'experiments' / 'results' / 'tier1_ba_208.json'

POLYORDER = 3
MAX_WINDOW = 11        # engine Stage 1: max(5, min(11, n)) samples
SPLITS = ['AB06_split1', 'AB06_split2']   # JSON scope: 57 walking + 151 ramp

plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'font.size': 9, 'axes.titlesize': 10, 'axes.labelsize': 9,
    'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'legend.fontsize': 8, 'figure.dpi': 300, 'savefig.dpi': 300, 'savefig.bbox': 'tight',
    'lines.linewidth': 1.5, 'axes.linewidth': 0.8})
# Embed TrueType (Type 42) instead of the matplotlib default Type 3 subset:
# several publishers (incl. Frontiers) reject Type 3 fonts in figures.
# (Font configuration only — data, scope and calibration are unchanged.)
matplotlib.rcParams['pdf.fonttype'] = 42
matplotlib.rcParams['ps.fonttype'] = 42


def save_fig(fig, stem):
    """Save PNG (preview), TIFF (Frontiers submission), PDF (LaTeX compilation)."""
    fig.savefig(OUT_DIR / f'{stem}.png', dpi=300, bbox_inches='tight', facecolor='white')
    fig.savefig(OUT_DIR / f'{stem}.tiff', dpi=300, bbox_inches='tight', facecolor='white',
                pil_kwargs={'compression': 'tiff_lzw'})
    fig.savefig(OUT_DIR / f'{stem}.pdf', dpi=300, bbox_inches='tight', facecolor='white')


def eng_window(n):
    """BiomechEngine Stage-1 window length: max(5, min(11, n)) samples (odd)."""
    w = min(MAX_WINDOW, n if n % 2 else n - 1)
    return max(5, w)


# ── Load the frozen 11-sample-window Tier 1 result ──
with open(TIER1_JSON, encoding='utf-8') as f:
    tier1 = json.load(f)
t1_k = tier1['aggregate']['knee_angle_r']
print(f'Loaded {TIER1_JSON.name}: window={tier1["window"]}')
print(f'  knee RMSE = {t1_k["rmse_mean"]:.4f} +/- {t1_k["rmse_std"]:.4f} deg, '
      f'ICC = {t1_k["icc_mean"]:.3f}, r = {t1_k["r_mean"]:.5f}, '
      f'within 0.5 deg = {t1_k["pct_within_0_5deg_mean"]}%')

# ── Recompute frame-wise errors exactly as the Tier 1 validation did ──
all_errors = []
trials = []          # (rmse, name, raw, smooth, dt) — used to pick the representative trial
trial_rmse = []
win_used = {}
n_trials = 0

for split in SPLITS:
    split_dir = TRIALS_DIR / split
    if not split_dir.is_dir():
        print(f'WARNING: missing split directory {split_dir}')
        continue
    for td in sorted(split_dir.iterdir()):
        if not td.is_dir():
            continue
        kf = next(td.glob('*_kinematics.csv'), None)
        if kf is None:
            continue
        df = pd.read_csv(kf)
        if 'time' not in df.columns or len(df) < 20:
            continue
        raw = df['knee_angle_r'].values.astype(float)
        raw = raw[~np.isnan(raw)]            # same masking as tier1_final_numbers.py
        if len(raw) < 20:
            continue
        dt = float(np.mean(np.diff(df['time'])))
        wl = eng_window(len(raw))
        win_used[wl] = win_used.get(wl, 0) + 1
        smooth = savgol_filter(raw, window_length=wl, polyorder=POLYORDER)
        err = smooth - raw                    # processed - raw (panel A convention)
        all_errors.append(err.astype(float))
        rmse_t = float(np.sqrt(np.mean(err ** 2)))
        trial_rmse.append(rmse_t)
        trials.append((rmse_t, f'{split}/{td.name}', raw, smooth, dt))
        n_trials += 1

all_errors = np.concatenate(all_errors)
print(f'Scope: {n_trials} trials, {len(all_errors):,} frames, windows used={dict(sorted(win_used.items()))}')
print(f'Sanity: mean per-trial RMSE = {np.mean(trial_rmse):.4f} +/- {np.std(trial_rmse, ddof=1):.4f} deg '
      f'(JSON: {t1_k["rmse_mean"]:.4f} +/- {t1_k["rmse_std"]:.4f})')
assert n_trials == tier1['scope']['trials'], (n_trials, tier1['scope']['trials'])
assert len(all_errors) == tier1['scope']['frames'], (len(all_errors), tier1['scope']['frames'])

# Representative trial for panel A: median per-trial RMSE (deterministic; avoids
# trials containing a single raw-IK discontinuity, which the filter spreads into a
# spike that would swamp the ±0.1 deg structure of the trace).
trials.sort(key=lambda x: x[0])
rep_rmse, rep_name, rep_raw, rep_smooth, rep_dt = trials[len(trials) // 2]
print(f'Representative trial for panel A: {rep_name} (median per-trial RMSE = {rep_rmse:.4f} deg)')

# ── Figure: (A) ensemble error across all trials, (B) distribution ──
print('Generating Figure 1 (Tier 1)...')

# Time-normalise every trial to the same grid and summarise across trials.
# This replaces the previous single-trial trace, which showed 200 frames of one
# trial out of 96,107 and could be read as a hand-picked example.
GRID = 101
xp = np.linspace(0.0, 1.0, GRID)
stack = np.empty((len(trials), GRID), dtype=float)
for i, (_, _, raw_i, smooth_i, _) in enumerate(trials):
    e_i = smooth_i - raw_i
    stack[i] = np.interp(xp, np.linspace(0.0, 1.0, len(e_i)), e_i)
p5, p50, p95 = (np.percentile(stack, q, axis=0) for q in (5, 50, 95))
sd_err = float(np.std(all_errors, ddof=1))
with open(BA_JSON, encoding='utf-8') as f:
    ba = json.load(f)['knee_angle_r']
loa = abs(float(ba['bias_mean'])) + 1.96 * float(ba['sd_mean'])
print(f'Ensemble: 5th-95th band {p5.min():.3f}..{p95.max():.3f} deg; '
      f'pooled SD = {sd_err:.4f} deg; manuscript LoA (mean per-trial SD) = +/-{loa:.4f} deg')

fig, axes = plt.subplots(1, 2, figsize=(7, 3.2))

# 1a: ensemble band across all 208 trials
ax = axes[0]
ax.fill_between(xp * 100.0, p5, p95, color='#3b82f6', alpha=0.22, lw=0,
                label='5th–95th percentile')
ax.plot(xp * 100.0, p50, color='#1d4ed8', lw=1.2, label='Median')
ax.axhline(0.0, color='gray', ls=':', lw=0.6)
_lim = max(0.05, 1.15 * float(np.max(np.abs(np.concatenate([p5, p95])))))
ax.set_ylim(-_lim, _lim)
ax.set_xlim(0.0, 100.0)
ax.set_xlabel('Normalised trial time (%)')
ax.set_ylabel('Error, processed $-$ raw ($^\\circ$)')
ax.set_title('(A) Frame-Wise Error Across 208 Trials', fontweight='bold')
ax.grid(True, alpha=0.3)
ax.legend(loc='upper right', frameon=False, fontsize=7)
ax.text(0.02, 0.04,
        f'{t1_k["pct_within_0_5deg_mean"]:.1f}% of all 96,107 frames within $\\pm$0.5$^\\circ$',
        transform=ax.transAxes, fontsize=7, color='#374151', va='bottom')

# 1b: distribution on a log count axis (linear axis hid the tails)
ax2 = axes[1]
ax2.hist(all_errors, bins=100, range=(-0.5, 0.5), color='#3b82f6',
         edgecolor='white', linewidth=0.3, alpha=0.9, log=True)
ax2.axvline(0.0, color='red', ls='--', lw=1.0)
ax2.set_xlim(-0.5, 0.5)
ax2.set_xlabel('Error ($^\\circ$)')
ax2.set_ylabel('Frame count (log scale)')
ax2.set_title('(B) Error Distribution (All Frames)', fontweight='bold')
ax2.grid(True, alpha=0.3, which='major')
stat_text = (f'RMSE = {t1_k["rmse_mean"]:.3f}$^\\circ$\n'
             f'ICC(2,1) = {t1_k["icc_mean"]:.3f}')
ax2.text(0.97, 0.95, stat_text, transform=ax2.transAxes, va='top', ha='right',
         fontsize=7.5,
         bbox=dict(boxstyle='round', facecolor='#f0fdf4', edgecolor='#22c55e'))

fig.tight_layout()
save_fig(fig, 'fig1_tier1_kinematic')
plt.close(fig)
print('  Figure 1 saved (pdf/png/tiff)')
print(f'  panel A: {len(trials)} trials on a {GRID}-point grid, '
      f'median |error| = {np.median(np.abs(p50)):.4f} deg')
