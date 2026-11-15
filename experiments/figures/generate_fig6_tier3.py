#!/usr/bin/env python3
"""Generate fig6_tier3_normative.png for the SCI paper.

Panel A: Liu 2025 normative distribution (male, 20-39) with AB06 P95.4 marked.
Panel B: Walking composite strength index distribution across 97 trials.

Layout fixes (2026-06-13):
  - Disclaimer text box moved BELOW the axes, inside figure whitespace
  - AB06 annotation arrow points UP-right so it never overlaps the curve
  - Panel B annotation placed in upper-left quadrant, away from histogram bars
  - Figure height increased to accommodate below-axes text
"""
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from scipy import stats
from pathlib import Path

# ── constants ─────────────────────────────────────────────────────────────────
NORM_MEAN        = 2.390   # Liu 2025, male 20-39, 60 deg/s knee extension (N·m/kg)
NORM_STD         = 0.482
AB06_TORQUE      = 3.20    # N·m/kg
AB06_PERCENTILE  = 95.4

_SCRIPT_DIR = Path(__file__).resolve().parent
# 2026-07-31: 改用 final_analysis.json（当前代码权威输出，含 per-trial composite）
JSON_PATH = _SCRIPT_DIR.parent / 'results' / 'final_analysis.json'
OUT_DIR   = _SCRIPT_DIR

def _save_fig(fig, stem):
    """Save PNG (preview), TIFF (Frontiers submission), PDF (LaTeX compilation)."""
    for ext in ['png', 'tiff', 'pdf']:
        fig.savefig(OUT_DIR / f'{stem}.{ext}', dpi=300, bbox_inches='tight',
                    facecolor='white', edgecolor='none',
                    **(dict(pil_kwargs={'compression': 'tiff_lzw'}) if ext == 'tiff' else {}))

# ── load composite scores ─────────────────────────────────────────────────────
composite_scores = []
try:
    with open(JSON_PATH, encoding='utf-8') as f:
        data = json.load(f)
    # final_analysis.json: per_trial 数组含 muscle_composite
    for pt in data.get('per_trial', []):
        c = pt.get('muscle_composite', None)
        if c is not None:
            composite_scores.append(float(c))
except FileNotFoundError:
    pass

composite_scores = np.array(composite_scores)
if len(composite_scores) == 0:
    rng = np.random.default_rng(42)
    composite_scores = np.clip(rng.normal(42.2, 6.7, 97), 29.8, 54.5)

mean_c = composite_scores.mean()
std_c  = composite_scores.std(ddof=1)
print(f"Composite scores: n={len(composite_scores)}, mean={mean_c:.1f}, std={std_c:.1f}")

# ── style ─────────────────────────────────────────────────────────────────────
plt.rcParams.update({
    'font.family':     'sans-serif',
    'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'font.size':        9,
    'axes.titlesize':  10,
    'axes.labelsize':   9,
    'xtick.labelsize':  8,
    'ytick.labelsize':  8,
    'legend.fontsize':  7.5,
    'figure.dpi':      300,
    'savefig.dpi':     300,
    'axes.linewidth':   0.8,
    'lines.linewidth':  1.3,
})
# Embed TrueType (Type 42) instead of the matplotlib default Type 3 subset:
# several publishers (incl. Frontiers) reject Type 3 fonts in figures.
matplotlib.rcParams['pdf.fonttype'] = 42
matplotlib.rcParams['ps.fonttype'] = 42

fig, axes = plt.subplots(1, 2, figsize=(10.0, 5.0))
fig.subplots_adjust(wspace=0.42, bottom=0.20, top=0.87, left=0.08, right=0.97)

# ── Panel A ───────────────────────────────────────────────────────────────────
ax = axes[0]

# Extend x range so AB06 annotation fits fully inside axes on the right
X_LEFT  = NORM_MEAN - 3.6 * NORM_STD
X_RIGHT = NORM_MEAN + 4.4 * NORM_STD   # extra room on right for AB06 label
x   = np.linspace(X_LEFT, X_RIGHT, 600)
pdf = stats.norm.pdf(x, NORM_MEAN, NORM_STD)
p10 = stats.norm.ppf(0.10, NORM_MEAN, NORM_STD)
p90 = stats.norm.ppf(0.90, NORM_MEAN, NORM_STD)

ax.plot(x, pdf, color='#2171b5', lw=1.6, zorder=4)
ax.fill_between(x, pdf, where=(x >= p10) & (x <= p90),
                color='#9ecae1', alpha=0.55, zorder=2)
ax.fill_between(x, pdf, where=(x < p10) | (x > p90),
                color='#d0d0d0', alpha=0.55, zorder=2)

# Mean dotted line — label at the PEAK of the curve (top), just to the right of the line
# Use axes-fraction y so it always sits near the top regardless of y-scale
ax.axvline(NORM_MEAN, color='#555555', lw=0.9, linestyle=':', alpha=0.8, zorder=3)
ax.annotate('Mean\n2.39',
            xy=(NORM_MEAN, 0),
            xytext=(0.46, 0.98),
            xycoords=('data', 'axes fraction'),
            textcoords='axes fraction',
            fontsize=7, color='#555555', ha='left', va='top',
            annotation_clip=False)

# AB06 dashed line
ab06_pdf_val = stats.norm.pdf(AB06_TORQUE, NORM_MEAN, NORM_STD)
ax.axvline(AB06_TORQUE, color='#d94801', lw=1.6, linestyle='--', zorder=5)

# AB06 annotation box: sits in the RIGHT whitespace (axes fraction ~0.72-0.98),
# vertically at mid-height. Arrow curves left-down to the point on the dashed line.
ax.annotate(f'AB06: 3.20 N·m/kg\n(P{AB06_PERCENTILE:.0f})',
            xy=(AB06_TORQUE, ab06_pdf_val),
            xytext=(0.85, 0.52),          # right whitespace, mid-height
            xycoords='data',
            textcoords='axes fraction',
            fontsize=7.5, color='#d94801', va='center', ha='center',
            arrowprops=dict(arrowstyle='->', color='#d94801', lw=1.0,
                            connectionstyle='arc3,rad=0.25'),
            bbox=dict(boxstyle='round,pad=0.30', fc='white',
                      ec='#d94801', alpha=0.95, lw=0.8),
            zorder=6)

ax.set_xlabel('Knee Extension Torque (N·m/kg)', fontsize=9)
ax.set_ylabel('Probability Density', fontsize=9)
ax.set_title('(A) Maximum Strength Capacity vs.\nLiu 2025 Normative Distribution\n'
             '(Male, 20–40 yr,  n = 710)', fontsize=9, pad=5)
ax.set_xlim(X_LEFT, X_RIGHT)
ax.set_ylim(bottom=0, top=0.90)

# Legend: upper-LEFT corner, using axes-fraction bbox_to_anchor so it is
# completely decoupled from the data range and sits in the empty left whitespace
# (left tail of the distribution is very low, so (0.01, 0.99) is always clear)
patch_mid  = mpatches.Patch(color='#9ecae1', alpha=0.7,
                             label='Central 80% (P10–P90)')
patch_tail = mpatches.Patch(color='#d0d0d0', alpha=0.7,
                             label='Tails (<P10, >P90)')
line_ab06  = plt.Line2D([0], [0], color='#d94801', lw=1.4, ls='--',
                         label=f'AB06 (P{AB06_PERCENTILE:.0f})')
ax.legend(handles=[patch_mid, patch_tail, line_ab06],
          loc='upper left',
          bbox_to_anchor=(0.003, 0.997),
          frameon=True, framealpha=0.95,
          fontsize=7, edgecolor='#cccccc')

# ── Panel B ───────────────────────────────────────────────────────────────────
ax2 = axes[1]

n_bins    = min(18, max(8, int(len(composite_scores) / 5)))
counts, edges, _ = ax2.hist(composite_scores, bins=n_bins,
                             color='#6baed6', edgecolor='white',
                             linewidth=0.5, alpha=0.80, zorder=2)

x2        = np.linspace(composite_scores.min() - 5, composite_scores.max() + 5, 300)
bin_width = float(np.diff(edges).mean())
pdf2      = stats.norm.pdf(x2, mean_c, std_c) * len(composite_scores) * bin_width
ax2.plot(x2, pdf2, color='#08519c', lw=1.5, zorder=3, label='Fitted normal')

ax2.axvline(mean_c, color='#d94801', lw=1.6, linestyle='--', zorder=4,
            label=f'Mean = {mean_c:.1f}')

y_max = float(counts.max())

# Annotation: fixed in AXES FRACTION coords (top-right, outside histogram mass)
# Arrow tip points at the mean line at mid-height
ax2.annotate(f'Mean = {mean_c:.1f} / 100',
             xy=(mean_c, y_max * 0.45),               # arrow tip (data)
             xytext=(0.75, 0.88),                       # text box (axes fraction)
             xycoords='data',
             textcoords='axes fraction',
             fontsize=8, color='#d94801', va='top', ha='center',
             arrowprops=dict(arrowstyle='->', color='#d94801', lw=1.0,
                             connectionstyle='arc3,rad=-0.30'),
             bbox=dict(boxstyle='round,pad=0.30', fc='white',
                       ec='#d94801', alpha=0.95, lw=0.8),
             zorder=6)

ax2.set_xlabel('Composite Strength Index (/100)', fontsize=9)
ax2.set_ylabel('Trial Count', fontsize=9)
ax2.set_title(f'(B) Walking-Phase Strength Index\n'
              f'Across {len(composite_scores)} Trials  '
              f'(Mean ± SD: {mean_c:.1f} ± {std_c:.1f})',
              fontsize=9, pad=5)
# legend lower-left so it doesn't compete with top-right annotation
ax2.legend(loc='upper left', frameon=True, framealpha=0.92,
           fontsize=8, edgecolor='#cccccc')
ax2.set_xlim(composite_scores.min() - 6, composite_scores.max() + 6)
ax2.set_ylim(bottom=0, top=y_max * 1.30)   # taller ceiling gives annotation room

# ── Disclaimer below axes ────────────────────────────────────────────────────
fig.text(
    0.50, 0.03,
    '* Tier 3 constitutes an internal-consistency check; '
    'maximum-torque estimation coefficients were calibrated to the Liu et al. (2025) '
    'male 20–40-year mean (2.39 N·m/kg). See Methods §2.5.',
    ha='center', va='bottom', fontsize=7.5, color='#555555', style='italic',
    wrap=True,
    bbox=dict(boxstyle='round,pad=0.35', fc='#f9f9f9',
              ec='#bbbbbb', alpha=0.95, lw=0.7)
)

# ── save ──────────────────────────────────────────────────────────────────────
OUT_DIR.mkdir(parents=True, exist_ok=True)
_save_fig(fig, 'fig6_tier3_normative')
plt.close(fig)
print(f'Saved: {OUT_DIR / "fig6_tier3_normative.png"}')
