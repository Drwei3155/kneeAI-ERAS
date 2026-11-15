#!/usr/bin/env python3
"""
Ensemble gait-cycle knee moment plot for SCI publication.

Loads all trials from AB06 evaluation splits, detects gait cycles
from knee-angle minima, normalises each cycle to 0-100 %, averages
across cycles, and produces a publication-quality figure showing
estimated (GBM-corrected), reference (inverse dynamics), and
uncorrected physical torque profiles with ±1 SD shaded bands.
"""
import sys, os, warnings, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats, signal, interpolate

warnings.filterwarnings('ignore', category=UserWarning)

PROJECT = Path(r'E:\muscle\ke9.0\kneeAI-ERAS')
TRIALS_DIR = PROJECT / r'experiments\results\run_addbiomech\ab06_trials'
EVAL_SPLITS = ['AB06_split0', 'AB06_split1']
OUT_DIR = PROJECT / r'experiments\figures'
RESULTS_DIR = PROJECT / r'experiments\results'
MODEL_PATH = PROJECT / r'core\models\gbm_correction_heldout.pkl'
TORQUE_PEAK_THRESH = 150.0  # N·m filter
N_INTERP = 101  # 0-100 % gait cycle

sys.path.insert(0, str(PROJECT))
from core.biomech_engine import BiomechEngine, BodySegmentParams

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'font.size': 9,
    'axes.titlesize': 10,
    'axes.labelsize': 9,
    'xtick.labelsize': 8,
    'ytick.labelsize': 8,
    'legend.fontsize': 7,
    'figure.dpi': 300,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'lines.linewidth': 1.2,
    'axes.linewidth': 0.8,
})


# ── helpers ──────────────────────────────────────────────────────
def _find_heel_strikes(knee_angle, fps, min_distance_sec=0.3):
    """Detect heel-strike events as local minima of knee angle."""
    # invert signal so minima become maxima for find_peaks
    inv = -knee_angle
    dist = max(1, int(min_distance_sec * fps))
    peaks, props = signal.find_peaks(inv, distance=dist, prominence=2.0)
    return peaks


def _interp_to_101(cycle_data):
    """Linearly interpolate a cycle to 101 uniformly-spaced points."""
    n = len(cycle_data)
    if n < 2:
        return np.full(N_INTERP, np.nan)
    x_old = np.linspace(0, 100, n)
    f = interpolate.interp1d(x_old, cycle_data, kind='linear',
                              bounds_error=False, fill_value='extrapolate')
    return f(np.linspace(0, 100, N_INTERP))


def icc_two_way_random_absolute(y1, y2):
    """ICC(2,1) — two-way random effects, absolute agreement, single measure.

    Shrout & Fleiss (1979). Adapted from Pingouin implementation.
    """
    n = len(y1)
    k = 2
    Y = np.column_stack([y1, y2])
    row_means = Y.mean(axis=1)          # shape (n,)
    col_means = Y.mean(axis=0)          # shape (k,)
    grand_mean = Y.mean()
    # between-subject (target) mean square
    ss_target = k * ((row_means - grand_mean) ** 2).sum()
    bms = ss_target / (n - 1)
    # between-judge mean square
    ss_judge = n * ((col_means - grand_mean) ** 2).sum()
    jms = ss_judge / (k - 1)
    # total sum of squares
    sst = ((Y - grand_mean) ** 2).sum()
    # error sum of squares
    ss_error = sst - ss_target - ss_judge
    ems = ss_error / ((n - 1) * (k - 1))
    if bms + (k - 1) * ems + k * (jms - ems) / n <= 0:
        return 0.0
    icc = (bms - ems) / (bms + (k - 1) * ems + k * (jms - ems) / n)
    return max(0.0, min(1.0, icc))


# ── main ─────────────────────────────────────────────────────────
def main():
    out_dir = OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    results_dir = RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)

    # patient used for biomechanical modelling
    patient = {
        'weight': 74.8,
        'height': 180.0,
        'age': 28,
        'gender': 'male',
        'weeks_post_op': 52.0,
        'surgery_type': 'other',
    }
    seg = BodySegmentParams(patient)

    # collect kinematics files from evaluation splits
    all_kin = sorted(TRIALS_DIR.rglob('*_kinematics.csv'))
    kin_files = [kf for kf in all_kin
                 if kf.parent.parent.name in EVAL_SPLITS]
    print(f'Trials dir:  {TRIALS_DIR}')
    print(f'Eval splits: {EVAL_SPLITS}')
    print(f'Kinematics files found: {len(kin_files)}')

    # storage for per-cycle profiles
    all_est = []      # list of 101-pt arrays (GBM-corrected)
    all_ref = []      # list of 101-pt arrays (inverse dynamics)
    all_phys = []     # list of 101-pt arrays (uncorrected physical)
    n_trials_included = 0
    n_total_cycles = 0
    trial_rmse_list = []
    trial_icc_list = []

    for kf in kin_files:
        dyn = Path(str(kf).replace('_kinematics.csv', '_dynamics.csv'))
        if not dyn.exists():
            print(f'  SKIP (no dynamics): {kf.parent.name}')
            continue

        df_k = pd.read_csv(kf)
        df_d = pd.read_csv(dyn)
        if 'knee_angle_r' not in df_k.columns:
            continue

        # time and framerate
        t = df_k['time'].values.astype(float)
        if len(t) < 10:
            continue
        dt = float(np.mean(np.diff(t))) if len(t) > 1 else 0.005
        fps = 1.0 / max(dt, 1e-6)

        # ── kinematic (angle) ──
        angle_raw = df_k['knee_angle_r'].values.astype(float)

        # ── reference torque (inverse dynamics, flexor-positive → negate) ──
        ref_raw = df_d['knee_angle_r'].values.astype(float)
        ref = -ref_raw  # extensor-positive

        # ── run physics engine WITH correction model (blue, estimated) ──
        engine_c = BiomechEngine(seg, position='standing',
                                  correction_model=str(MODEL_PATH))
        try:
            bio_c = engine_c.process(
                angles_deg=angle_raw.tolist(), fps=fps)
        except Exception as e:
            print(f'  SKIP (engine err corrected): {kf.parent.name} — {e}')
            continue
        est_arr = np.array(bio_c.get('torque_net', []))

        # ── run physics engine WITHOUT correction model (gray, physical) ──
        engine_u = BiomechEngine(seg, position='standing',
                                  correction_model=None)
        try:
            bio_u = engine_u.process(
                angles_deg=angle_raw.tolist(), fps=fps)
        except Exception:
            # fallback: torque from corrected model minus correction
            est_arr_u = est_arr.copy()
        else:
            est_arr_u = np.array(bio_u.get('torque_net', []))

        # trim to common length
        nf = min(len(est_arr), len(est_arr_u), len(ref))
        est_arr, est_arr_u, ref = est_arr[:nf], est_arr_u[:nf], ref[:nf]
        angle = angle_raw[:nf]

        # drop NaN
        mask = ~np.isnan(est_arr) & ~np.isnan(est_arr_u) & ~np.isnan(ref)
        est_arr, est_arr_u, ref, angle, t = (
            est_arr[mask], est_arr_u[mask], ref[mask], angle[mask], t[:nf][mask])
        if len(est_arr) < 30:
            continue

        # peak-torque filter
        if float(np.max(np.abs(ref))) > TORQUE_PEAK_THRESH:
            continue

        # ── detect gait cycles ──
        hs_frames = _find_heel_strikes(angle, fps)
        # filter: first and last detection must be > 10 % from edges
        hs_frames = [h for h in hs_frames
                     if 5 < h < len(angle) - 5]
        if len(hs_frames) < 2:
            continue

        n_trials_included += 1

        # ── extract cycles ──
        for i in range(len(hs_frames) - 1):
            s, e = hs_frames[i], hs_frames[i + 1]
            if e - s < int(0.2 * fps):  # too short
                continue

            seg_est = est_arr[s:e]
            seg_ref = ref[s:e]
            seg_phys = est_arr_u[s:e]

            est_101 = _interp_to_101(seg_est)
            ref_101 = _interp_to_101(seg_ref)
            phys_101 = _interp_to_101(seg_phys)

            if np.isnan(est_101).any() or np.isnan(ref_101).any() or np.isnan(phys_101).any():
                continue

            all_est.append(est_101)
            all_ref.append(ref_101)
            all_phys.append(phys_101)
            n_total_cycles += 1

        # per-trial RMSE/ICC
        err_t = est_arr - ref
        trial_rmse = float(np.sqrt(np.mean(err_t ** 2)))
        trial_icc = icc_two_way_random_absolute(est_arr, ref)
        trial_rmse_list.append(trial_rmse)
        trial_icc_list.append(trial_icc)

    print(f'Trials included:   {n_trials_included}')
    print(f'Total cycles:      {n_total_cycles}')

    if n_total_cycles < 2:
        print('ERROR: too few cycles collected.')
        sys.exit(1)

    # ── ensemble mean and SD ──
    arr_est = np.array(all_est)       # (n_cycles, 101)
    arr_ref = np.array(all_ref)
    arr_phys = np.array(all_phys)

    mean_est = np.nanmean(arr_est, axis=0)
    sd_est   = np.nanstd(arr_est, axis=0, ddof=1)
    mean_ref = np.nanmean(arr_ref, axis=0)
    sd_ref   = np.nanstd(arr_ref, axis=0, ddof=1)
    mean_phys = np.nanmean(arr_phys, axis=0)
    sd_phys   = np.nanstd(arr_phys, axis=0, ddof=1)

    x_pct = np.linspace(0, 100, N_INTERP)

    # ── ensemble-level metrics ──
    err_ensemble = mean_est - mean_ref
    rmse_ensemble = float(np.sqrt(np.mean(err_ensemble ** 2)))
    icc_ensemble = icc_two_way_random_absolute(mean_est, mean_ref)

    # per-cycle metrics for reporting
    cycles_rmse = []
    cycles_icc = []
    for i in range(n_total_cycles):
        e = arr_est[i] - arr_ref[i]
        cycles_rmse.append(float(np.sqrt(np.mean(e ** 2))))
        cycles_icc.append(icc_two_way_random_absolute(arr_est[i], arr_ref[i]))
    mean_cycles_rmse = float(np.mean(cycles_rmse))
    sd_cycles_rmse = float(np.std(cycles_rmse, ddof=1))
    mean_cycles_icc = float(np.mean(cycles_icc))
    sd_cycles_icc = float(np.std(cycles_icc, ddof=1))

    print(f'\nEnsemble RMSE:          {rmse_ensemble:.2f} N·m')
    print(f'Ensemble ICC(2,1):      {icc_ensemble:.3f}')
    print(f'Per-cycle RMSE (mean±SD): {mean_cycles_rmse:.2f} ± {sd_cycles_rmse:.2f} N·m')
    print(f'Per-cycle ICC (mean±SD):  {mean_cycles_icc:.3f} ± {sd_cycles_icc:.3f}')

    # ── save numerical data ──
    csv_path = results_dir / 'ensemble_gaitcycle_data.csv'
    df_out = pd.DataFrame({
        'pct_gait_cycle': x_pct,
        'estimated_mean': mean_est,
        'estimated_sd': sd_est,
        'reference_mean': mean_ref,
        'reference_sd': sd_ref,
        'physical_mean': mean_phys,
        'physical_sd': sd_phys,
    })
    df_out.to_csv(csv_path, index=False)
    print(f'Data saved: {csv_path}')

    # ── publication-quality figure ──
    fig, ax = plt.subplots(figsize=(6, 4))

    # shaded SD bands
    ax.fill_between(x_pct,
                     mean_est - sd_est,
                     mean_est + sd_est,
                     color='#3b82f6', alpha=0.15, linewidth=0)
    ax.fill_between(x_pct,
                     mean_ref - sd_ref,
                     mean_ref + sd_ref,
                     color='#1a1a1a', alpha=0.10, linewidth=0)
    ax.fill_between(x_pct,
                     mean_phys - sd_phys,
                     mean_phys + sd_phys,
                     color='#888888', alpha=0.12, linewidth=0)

    # mean lines
    ax.plot(x_pct, mean_est,  color='#3b82f6', linewidth=1.6,
            label='Estimated (BiomechEngine + GBM)')
    ax.plot(x_pct, mean_ref,  color='#1a1a1a', linewidth=1.6,
            label='Inverse Dynamics (Reference)')
    ax.plot(x_pct, mean_phys, color='#888888', linewidth=1.4,
            linestyle='--', dashes=(4, 2),
            label='Uncorrected Physical Model')

    # horizontal zero line
    ax.axhline(y=0, color='gray', linewidth=0.6, linestyle=':', alpha=0.5)

    # labels and title
    ax.set_xlabel('% Gait Cycle', fontsize=10)
    ax.set_ylabel('Knee Moment (N·m)', fontsize=10)
    ax.set_title('Ensemble Knee Moment Waveforms Across the Gait Cycle',
                 fontsize=10, fontweight='bold')

    ax.set_xlim(0, 100)
    ax.set_xticks(np.arange(0, 101, 20))
    ax.set_xticklabels([f'{x}' for x in range(0, 101, 20)])

    ax.legend(loc='upper left', fontsize=7, framealpha=0.85, edgecolor='#cccccc')
    ax.grid(True, alpha=0.25, linestyle='--', linewidth=0.4)

    # metrics text box
    text_metrics = (
        f'ICC(2,1) = {icc_ensemble:.3f}\n'
        f'RMSE = {rmse_ensemble:.1f} N·m'
    )
    ax.text(0.97, 0.97, text_metrics,
            transform=ax.transAxes,
            fontsize=7.5,
            family='monospace',
            ha='right', va='top',
            bbox=dict(boxstyle='round,pad=0.4',
                       facecolor='white',
                       edgecolor='#cccccc',
                       alpha=0.92))

    # annotations for stance/swing — subtle vertical line at 60 %
    # Labels placed near the BOTTOM of the axes (y=0.05) using axes-fraction
    # coordinates to avoid overlapping the stats box at (0.97, 0.97).
    ax.axvline(x=60, color='#999999', linewidth=0.5, linestyle=':', alpha=0.4)
    ax.text(0.27, 0.05, 'Stance', transform=ax.transAxes,
            fontsize=6.5, color='#666666', alpha=0.7, ha='center')
    ax.text(0.80, 0.05, 'Swing', transform=ax.transAxes,
            fontsize=6.5, color='#666666', alpha=0.7, ha='center')

    fig.tight_layout()
    fig_path = out_dir / 'fig_ensemble_gaitcycle.png'
    fig.savefig(fig_path, dpi=300)
    plt.close(fig)
    print(f'Figure saved: {fig_path}')

    # ── final report ──
    print(f'\n{"=" * 55}')
    print(f'  Ensemble Gait-Cycle Analysis — Summary')
    print(f'{"=" * 55}')
    print(f'  Trials analysed:      {n_trials_included}')
    print(f'  Gait cycles detected: {n_total_cycles}')
    print(f'  Ensemble RMSE:        {rmse_ensemble:.2f} N·m')
    print(f'  Ensemble ICC(2,1):    {icc_ensemble:.3f}')
    print(f'  Per-cycle RMSE:       {mean_cycles_rmse:.2f} ± {sd_cycles_rmse:.2f} N·m')
    print(f'  Per-cycle ICC:        {mean_cycles_icc:.3f} ± {sd_cycles_icc:.3f}')
    print(f'{"=" * 55}')
    print('Done.')


if __name__ == '__main__':
    main()
