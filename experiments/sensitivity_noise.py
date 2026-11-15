#!/usr/bin/env python3
'''Noise sensitivity analysis: how does Gaussian noise in knee angle affect torque RMSE?'''
import json, sys, os
from pathlib import Path
import numpy as np; import pandas as pd
from scipy import stats

PROJECT = Path(r'E:\muscle\ke9.0\kneeAI-ERAS')
TRIALS_DIR = PROJECT / r'experiments\results\run_addbiomech\ab06_trials'
EVAL_SPLITS = ['AB06_split0', 'AB06_split1']
OUT_DIR = PROJECT / r'experiments\results'
OUT_FILE = OUT_DIR / 'noise_sensitivity_results.json'

sys.path.insert(0, str(PROJECT))
from core.biomech_engine import BiomechEngine, BodySegmentParams

# Patient parameters (same as generate_all_figures.py)
# 注意：BodySegmentParams 的查表键是中文（"男"/"女"/"其他"）。
# 此前误传 'male'/'other'，查表失败并静默回退默认系数，导致 torq_max_ham 由
# 187.0 降到 130.9、截断界由 93.5 降到 65.5 N·m，RMSE 基线因此偏高约 4.7 N·m。
patient = {'weight': 74.8, 'height': 180.0, 'age': 28, 'gender': '男',
           'weeks_post_op': 52.0, 'surgery_type': '其他'}
seg = BodySegmentParams(patient)

# Noise levels (standard deviation in degrees)
NOISE_SIGMAS = [0, 1, 2, 5]
TORQUE_PEAK_THRESH = 150  # N·m

# Collect all kinematics files from evaluation splits
all_kin_files = sorted(TRIALS_DIR.rglob('*_kinematics.csv'))
kin_files = [kf for kf in all_kin_files
             if kf.parent.parent.name in EVAL_SPLITS]
print(f'TRIALS_DIR: {TRIALS_DIR}')
print(f'EVAL_SPLITS: {EVAL_SPLITS}')
print(f'Total kinematics files found: {len(all_kin_files)}')
print(f'Filtered to evaluation splits: {len(kin_files)}')

# Set global random seed for reproducibility
np.random.seed(42)

# Structure: results[sigma] = list of per-trial RMSE values
results = {s: [] for s in NOISE_SIGMAS}
trial_errors = []
n_processed = 0

for kf in kin_files:
    dyn = Path(str(kf).replace('_kinematics.csv', '_dynamics.csv'))
    if not dyn.exists():
        trial_errors.append(f'{kf.parent.parent.name}/{kf.parent.name}: dynamics missing')
        continue

    df_k = pd.read_csv(kf)
    df_d = pd.read_csv(dyn)

    if 'knee_angle_r' not in df_k.columns:
        trial_errors.append(f'{kf.parent.parent.name}/{kf.parent.name}: knee_angle_r column missing')
        continue

    dt = float(np.mean(np.diff(df_k['time']))) if len(df_k) > 1 else 0.005
    fps_val = 1.0 / max(dt, 0.0001)

    # Ground truth torque from dynamics (negate: OpenSim flexor-positive -> extensor-positive)
    gt_raw = df_d['knee_angle_r'].values.astype(float)
    gt = -gt_raw

    # Filter out NaN and ensure sufficient length
    valid_gt = ~np.isnan(gt)
    if np.sum(valid_gt) < 20:
        trial_errors.append(f'{kf.parent.parent.name}/{kf.parent.name}: insufficient valid GT frames')
        continue

    # Peak torque filter
    peak_gt = float(np.max(np.abs(gt[valid_gt])))
    if peak_gt > TORQUE_PEAK_THRESH:
        trial_errors.append(f'{kf.parent.parent.name}/{kf.parent.name}: peak GT {peak_gt:.1f} > {TORQUE_PEAK_THRESH} N·m')
        continue

    # Original angle
    angle_orig = df_k['knee_angle_r'].values.astype(float)
    n_frames = min(len(angle_orig), len(gt))

    # Truncate to same length
    angle_orig = angle_orig[:n_frames]
    gt = gt[:n_frames]

    # Drop NaN in either
    mask = ~np.isnan(angle_orig) & ~np.isnan(gt)
    angle_orig = angle_orig[mask]
    gt = gt[mask]

    if len(angle_orig) < 20:
        trial_errors.append(f'{kf.parent.parent.name}/{kf.parent.name}: <20 valid frames after NaN drop')
        continue

    # Process each noise level; collect RMSEs; skip trial if ANY noise level fails
    trial_rmse = {}
    trial_ok = True

    for sigma in NOISE_SIGMAS:
        if sigma == 0:
            angles_noisy = angle_orig.tolist()
        else:
            noise = np.random.normal(0, sigma, size=len(angle_orig))
            angles_noisy = (angle_orig + noise).tolist()

        try:
            engine = BiomechEngine(seg, position='站立',
                correction_model=str(PROJECT / r'core\models\gbm_correction_heldout.pkl'))
            bio = engine.process(angles_deg=angles_noisy, fps=fps_val)
        except Exception as e:
            trial_errors.append(
                f'{kf.parent.parent.name}/{kf.parent.name} (sigma={sigma}deg): {e}')
            trial_ok = False
            break

        est = np.array(bio.get('torque_net', []))
        if len(est) == 0:
            trial_errors.append(
                f'{kf.parent.parent.name}/{kf.parent.name} (sigma={sigma}deg): empty torque output')
            trial_ok = False
            break

        # Align lengths
        n_min = min(len(est), len(gt))
        est_a, gt_a = est[:n_min], gt[:n_min]

        mask2 = ~np.isnan(est_a) & ~np.isnan(gt_a)
        est_a, gt_a = est_a[mask2], gt_a[mask2]

        if len(est_a) < 20:
            trial_errors.append(
                f'{kf.parent.parent.name}/{kf.parent.name} (sigma={sigma}deg): <20 valid est-GT pairs')
            trial_ok = False
            break

        trial_rmse[sigma] = float(np.sqrt(np.mean((est_a - gt_a) ** 2)))

    if not trial_ok:
        continue

    # All noise levels succeeded — record RMSEs
    for sigma in NOISE_SIGMAS:
        results[sigma].append(trial_rmse[sigma])
    n_processed += 1

print(f'\nProcessed {n_processed} trials, skipped {len(trial_errors)} trial-variants')

# Compute aggregate statistics
sigmas_sorted = sorted(NOISE_SIGMAS)
baseline_mean = np.mean(results[0]) if results[0] else 0.0

aggregate = {}
for sigma in sigmas_sorted:
    vals = results[sigma]
    n_trials = len(vals)
    if n_trials == 0:
        aggregate[str(sigma)] = {
            'n_trials': 0, 'rmse_mean': None, 'rmse_std': None,
            'rmse_median': None, 'rmse_q25': None, 'rmse_q75': None,
            'rmse_increase_vs_baseline': None,
            'rmse_increase_pct': None,
        }
        continue

    mean_rmse = float(np.mean(vals))
    std_rmse = float(np.std(vals, ddof=1))
    median_rmse = float(np.median(vals))
    q25 = float(np.percentile(vals, 25))
    q75 = float(np.percentile(vals, 75))

    # RMSE increase relative to sigma=0 baseline
    if sigma == 0:
        increase = 0.0
        increase_pct = 0.0
    else:
        increase = mean_rmse - baseline_mean
        increase_pct = (increase / baseline_mean * 100) if baseline_mean > 0 else 0.0

    aggregate[str(sigma)] = {
        'n_trials': n_trials,
        'rmse_mean': round(mean_rmse, 3),
        'rmse_std': round(std_rmse, 3),
        'rmse_median': round(median_rmse, 3),
        'rmse_q25': round(q25, 3),
        'rmse_q75': round(q75, 3),
        'rmse_increase_vs_baseline': round(increase, 3),
        'rmse_increase_pct': round(increase_pct, 2),
    }

output = {
    'description': 'Noise sensitivity: Gaussian noise (degrees) added to knee_angle_r, '
                   'RMSE computed between BiomechEngine+GBM estimated torque and inverse dynamics ground truth.',
    'patient': patient,
    'eval_splits': EVAL_SPLITS,
    'torque_peak_threshold_Nm': TORQUE_PEAK_THRESH,
    'noise_sigmas_deg': NOISE_SIGMAS,
    'n_trials_processed': n_processed,
    'n_trial_variant_errors': len(trial_errors),
    'trial_errors': trial_errors[:50],  # cap at 50 to keep file manageable
    'results': aggregate,
}

# Save to file
OUT_DIR.mkdir(parents=True, exist_ok=True)
with open(OUT_FILE, 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2, ensure_ascii=False)
print(f'\nResults saved to: {OUT_FILE}')

# Print summary to stdout
print('\n' + '=' * 70)
print('NOISE SENSITIVITY ANALYSIS RESULTS')
print('=' * 70)
print(f'{"Sigma":>8s}  {"N":>5s}  {"RMSE mean":>10s}  {"RMSE SD":>8s}  '
      f'{"Median":>8s}  {"Q25-Q75":>12s}  {"Increase":>9s}  {"Increase%":>10s}')
print('-' * 70)
for sigma in sigmas_sorted:
    r = aggregate[str(sigma)]
    n = r['n_trials']
    if n == 0:
        print(f'{sigma:>8d}  {0:>5d}  {"N/A":>10s}')
        continue
    mean_rmse = r['rmse_mean']
    std_rmse = r['rmse_std']
    median_rmse = r['rmse_median']
    q25 = r['rmse_q25']
    q75 = r['rmse_q75']
    increase = r['rmse_increase_vs_baseline']
    increase_pct = r['rmse_increase_pct']
    print(f'{sigma:>8d}  {n:>5d}  {mean_rmse:>10.3f}  {std_rmse:>8.3f}  '
          f'{median_rmse:>8.3f}  [{q25:>6.3f}, {q75:>6.3f}]  '
          f'{increase:>+9.3f}  {increase_pct:>+9.2f}%')
print('=' * 70)
print(f'\nBaseline (σ=0°) RMSE: {baseline_mean:.3f} N·m')
print(f'Trials processed: {n_processed}')
print(f'Trial-variant errors: {len(trial_errors)} (first 10 shown)')
for err in trial_errors[:10]:
    print(f'  - {err}')
if len(trial_errors) > 10:
    print(f'  ... ({len(trial_errors) - 10} more)')
print('Done!')
