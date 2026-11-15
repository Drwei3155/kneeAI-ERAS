#!/usr/bin/env python3
"""
Generate fig1_pipeline.png — BiomechEngine four-stage pipeline overview.
Completely redrawn with matplotlib to fix clipping and overlap issues.
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

from pathlib import Path as _P

OUT_DIR = _P(__file__).resolve().parent
OUT_PATH = OUT_DIR / 'fig1_pipeline.png'

def _save_fig(fig, stem):
    """Save PNG (preview), TIFF (Frontiers submission), PDF (LaTeX compilation)."""
    for ext in ['png', 'tiff', 'pdf']:
        fig.savefig(OUT_DIR / f'{stem}.{ext}', dpi=300, bbox_inches='tight',
                    facecolor='white', edgecolor='none',
                    **(dict(pil_kwargs={'compression': 'tiff_lzw'}) if ext == 'tiff' else {}))

# ── colour palette ────────────────────────────────────────────────────────────
BLUE_DARK  = '#1A56DB'   # header background
BLUE_LIGHT = '#E8F0FE'   # body background
GREEN_DARK = '#166534'   # tier text
GREEN_BG   = '#DCFCE7'   # tier box background
GREEN_EDGE = '#166534'   # tier box border
ARROW_COL  = '#374151'

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'figure.dpi': 300,
    'savefig.dpi': 300,
})
# Embed TrueType (Type 42) instead of the matplotlib default Type 3 subset:
# several publishers (incl. Frontiers) reject Type 3 fonts in figures.
matplotlib.rcParams['pdf.fonttype'] = 42
matplotlib.rcParams['ps.fonttype'] = 42

# ── figure canvas ─────────────────────────────────────────────────────────────
fig = plt.figure(figsize=(7.09, 3.29))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 14)
ax.set_ylim(0, 6.5)
ax.axis('off')

# ── title ─────────────────────────────────────────────────────────────────────
ax.text(7, 6.15, 'BiomechEngine: Four-Stage Biomechanical Pipeline',
        ha='center', va='center', fontsize=15, fontweight='bold', color='#111827')
ax.text(7, 5.78,
        'AddBiomechanics AB06  ·  Three-tier validation framework',
        ha='center', va='center', fontsize=8.5, color='#6B7280')

# ── stage layout ─────────────────────────────────────────────────────────────
# Four boxes, centered in x=0..14; all arrows uniform 0.33 d.u.
STAGE_X = [0.96, 4.09, 7.22, 10.35]  # left edge of each stage box
BOX_W   = 2.70
BOX_TOP = 5.30   # top of the main (blue-border) box
BOX_H   = 3.47   # total height of main box (header + body), shortened 1/10
TIER_H  = 1.20   # height of green tier box below main box
HEADER_H = 0.80  # height of blue header within main box
GAP_BELOW = 0.06 # gap between main box bottom and tier box top

stages = [
    {
        'title': 'Stage 1\nKinematic\nProcessing',
        'bullets': ['Savitzky-Golay filter', 'Kalman filtering', 'Angle normalisation'],
        'tier_label': 'Tier 1',
        'tier_text': 'RMSE < 0.3°\nICC ≈ 1.000\n208 trials',
    },
    {
        'title': 'Stage 2\nMusculoskeletal\nModeling',
        'bullets': ['Hill-type muscle model', 'Body segment params', 'Net joint torque'],
        'tier_label': None,
        'tier_text': None,
    },
    {
        'title': 'Stage 3\nGBM Residual\nCorrection',
        'bullets': ['Gradient boosting', 'Held-out evaluation', 'Bias correction'],
        'tier_label': 'Tier 2',
        # 数值来源：experiments/results/final_analysis.json（唯一数字源）
        # rmse 26.779±7.376 | WAI 0.9926±0.0047 | 97 trials | 改善 49.7%
        'tier_text': 'RMSE = 26.78 ± 7.38 N·m\nICC(2,1) = 0.144 (SD 0.151)\n97 trials  ·  49.7% ↓RMSE',
    },
    {
        'title': 'Stage 4\nStrength Index\nDerivation',
        'bullets': ['Quadriceps Index', 'Hamstring Index', 'Composite Score'],
        'tier_label': 'Tier 3',
        'tier_text': 'Liu 2025 norms\nn = 2,208\n95.4th percentile',
    },
]

for i, (sx, stg) in enumerate(zip(STAGE_X, stages)):
    cx = sx + BOX_W / 2          # centre x
    main_bot = BOX_TOP - BOX_H   # bottom y of main box

    # ── outer blue-border rectangle ──────────────────────────────────
    main_box = FancyBboxPatch(
        (sx, main_bot), BOX_W, BOX_H,
        boxstyle='round,pad=0.04',
        linewidth=1.8, edgecolor=BLUE_DARK, facecolor='white', zorder=2
    )
    ax.add_patch(main_box)

    # ── blue header ──────────────────────────────────────────────────
    hdr_bot = BOX_TOP - HEADER_H
    hdr_box = FancyBboxPatch(
        (sx + 0.04, hdr_bot), BOX_W - 0.08, HEADER_H - 0.04,
        boxstyle='round,pad=0.03',
        linewidth=0, facecolor=BLUE_DARK, zorder=3
    )
    ax.add_patch(hdr_box)

    # ── stage title text ─────────────────────────────────────────────
    ax.text(cx, hdr_bot + (HEADER_H - 0.04) / 2,
            stg['title'],
            ha='center', va='center', fontsize=8.5, fontweight='bold',
            color='white', zorder=4, linespacing=1.35)

    # ── body background (light blue) ────────────────────────────────
    body_top = hdr_bot
    body_h   = BOX_H - HEADER_H
    body_box = FancyBboxPatch(
        (sx + 0.04, main_bot), BOX_W - 0.08, body_h - 0.04,
        boxstyle='round,pad=0.02',
        linewidth=0, facecolor=BLUE_LIGHT, zorder=2
    )
    ax.add_patch(body_box)

    # ── bullet points ────────────────────────────────────────────────
    bullet_start_y = body_top - 0.32
    bullet_step    = 0.46
    for j, bullet in enumerate(stg['bullets']):
        by = bullet_start_y - j * bullet_step
        ax.text(sx + 0.22, by, '•', ha='left', va='center',
                fontsize=9, color=BLUE_DARK, zorder=4)
        ax.text(sx + 0.38, by, bullet, ha='left', va='center',
                fontsize=7.5, color='#1F2937', zorder=4)

    # ── tier box (green) ─────────────────────────────────────────────
    if stg['tier_label']:
        tier_top = main_bot - GAP_BELOW
        tier_bot = tier_top - TIER_H
        tier_box = FancyBboxPatch(
            (sx, tier_bot), BOX_W, TIER_H,
            boxstyle='round,pad=0.04',
            linewidth=1.5, edgecolor=GREEN_EDGE, facecolor=GREEN_BG, zorder=2
        )
        ax.add_patch(tier_box)
        # tier label
        ax.text(cx, tier_bot + TIER_H - 0.20,
                stg['tier_label'],
                ha='center', va='center', fontsize=8.5, fontweight='bold',
                color=GREEN_DARK, zorder=4)
        # tier metrics
        ax.text(cx, tier_bot + TIER_H * 0.40,
                stg['tier_text'],
                ha='center', va='center', fontsize=7, color=GREEN_DARK,
                zorder=4, linespacing=1.4)

# ── arrows between stages ─────────────────────────────────────────────────────
arrow_y = BOX_TOP - BOX_H / 2
for i in range(3):
    x_start = STAGE_X[i] + BOX_W + 0.04
    x_end   = STAGE_X[i + 1] - 0.06
    ax.annotate('',
                xy=(x_end, arrow_y), xytext=(x_start, arrow_y),
                arrowprops=dict(arrowstyle='->', color=ARROW_COL,
                                lw=1.3, mutation_scale=8),
                zorder=5)

# ── input / output labels ────────────────────────────────────────────────────
# Text at same y-level as the arrows, far enough horizontally to not touch.
_y1 = arrow_y + 0.20
_y2 = arrow_y
_y3 = arrow_y - 0.20

# Input arrow + label (left) — all arrows uniform 0.33 d.u.
in_x  = STAGE_X[0] - 0.41
ax.annotate('',
            xy=(STAGE_X[0] - 0.04, arrow_y), xytext=(in_x + 0.04, arrow_y),
            arrowprops=dict(arrowstyle='->', color=ARROW_COL, lw=1.3, mutation_scale=8),
            zorder=5)
ax.text(in_x - 0.32, _y1, 'Knee',   ha='center', va='center', fontsize=7, color='#374151')
ax.text(in_x - 0.32, _y2, 'Angles', ha='center', va='center', fontsize=7, color='#374151')
ax.text(in_x - 0.32, _y3, '(°)',    ha='center', va='center', fontsize=7, color='#374151')

# Output arrow + label (right) — all arrows uniform 0.33 d.u.
out_x  = STAGE_X[3] + BOX_W + 0.41
ax.annotate('',
            xy=(out_x - 0.04, arrow_y), xytext=(STAGE_X[3] + BOX_W + 0.04, arrow_y),
            arrowprops=dict(arrowstyle='->', color=ARROW_COL, lw=1.3, mutation_scale=8),
            zorder=5)
ax.text(out_x + 0.32, _y1, 'Strength', ha='center', va='center', fontsize=7, color='#374151')
ax.text(out_x + 0.32, _y2, 'Index',    ha='center', va='center', fontsize=7, color='#374151')
ax.text(out_x + 0.32, _y3, '(0-100)',  ha='center', va='center', fontsize=7, color='#374151')

_save_fig(fig, 'fig1_pipeline')
plt.close(fig)
print(f'Saved: {OUT_DIR / "fig1_pipeline.png"}')
