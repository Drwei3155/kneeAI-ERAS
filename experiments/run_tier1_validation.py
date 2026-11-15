#!/usr/bin/env python3
"""Tier 1: 运动学处理管线保真性验证"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from scipy.signal import savgol_filter

TRIALS_DIR = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials")
OUTPUT_FILE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\tier1_kinematic_validation.json")

JOINTS = ["knee_angle_r", "ankle_angle_r", "hip_flexion_r"]
POLYORDER = 3
MAX_WINDOW = 21

def savgol_window(fps, max_window=MAX_WINDOW):
    wl = min(int(fps / 2) * 2 + 1, max_window)
    return max(wl, 5)

def icc_2_1(x, y):
    n = len(x)
    s2_x = np.var(x, ddof=1); s2_y = np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2_x + s2_y + (np.mean(x) - np.mean(y))**2
    msw = 2 * (s2_x + s2_y - 2*cov) / n
    if msb + msw == 0: return 0.0
    return float(np.clip((msb - msw) / (msb + msw), -1, 1))

def compute_metrics(raw, smoothed):
    n = len(raw); errors = raw - smoothed
    rmse = float(np.sqrt(np.mean(errors**2)))
    mae = float(np.mean(np.abs(errors)))
    max_err = float(np.max(np.abs(errors)))
    r, p = stats.pearsonr(raw, smoothed)
    icc_val = icc_2_1(raw, smoothed)
    mean_diff = float(np.mean(errors))
    std_diff = float(np.std(errors, ddof=1))
    loa_lower = mean_diff - 1.96 * std_diff
    loa_upper = mean_diff + 1.96 * std_diff
    pct_lt_0_5 = float(np.mean(np.abs(errors) < 0.5) * 100)
    pct_lt_1_0 = float(np.mean(np.abs(errors) < 1.0) * 100)
    return dict(n_frames=n, rmse_deg=round(rmse,4), mae_deg=round(mae,4),
                max_error_deg=round(max_err,4), pearson_r=round(r,6),
                pearson_p=float(p), icc_2_1=round(icc_val,6),
                bland_altman_mean=round(mean_diff,4), bland_altman_std=round(std_diff,4),
                loa_95_lower=round(loa_lower,4), loa_95_upper=round(loa_upper,4),
                pct_within_0_5deg=pct_lt_0_5, pct_within_1_0deg=pct_lt_1_0)

all_results = {j: [] for j in JOINTS}
trial_count = 0

for split_dir in sorted(TRIALS_DIR.iterdir()):
    if not split_dir.is_dir(): continue
    for trial_dir in sorted(split_dir.iterdir()):
        if not trial_dir.is_dir(): continue
        k_file = next(trial_dir.glob("*_kinematics.csv"), None)
        if k_file is None: continue
        df = pd.read_csv(k_file)
        if "time" not in df.columns or len(df) < 20: continue
        dt = np.mean(np.diff(df["time"])) if len(df) > 1 else 0.005
        fps = 1.0 / max(dt, 0.0001)
        wl = savgol_window(fps)
        trial_count += 1
        for joint in JOINTS:
            if joint not in df.columns: continue
            raw = df[joint].values.astype(np.float64)
            valid = ~np.isnan(raw)
            raw_v = raw[valid]
            if len(raw_v) < 10: continue
            smoothed = savgol_filter(raw_v, window_length=wl, polyorder=POLYORDER)
            m = compute_metrics(raw_v, smoothed)
            m["trial"] = f"{split_dir.name}/{trial_dir.name}"
            m["fps"] = round(fps, 1)
            m["window"] = wl
            all_results[joint].append(m)
        if trial_count % 20 == 0:
            print(f"  已处理 {trial_count} trials...")

print(f"\n总计: {trial_count} 个 trial")

aggregate = {}
for joint in JOINTS:
    trials = all_results[joint]
    if not trials: continue
    rmse_list = [t["rmse_deg"] for t in trials]
    mae_list  = [t["mae_deg"] for t in trials]
    r_list    = [t["pearson_r"] for t in trials]
    icc_list  = [t["icc_2_1"] for t in trials]
    ba_list   = [t["bland_altman_mean"] for t in trials]
    pct05_list = [t["pct_within_0_5deg"] for t in trials]
    pct10_list = [t["pct_within_1_0deg"] for t in trials]
    n_frames = sum(t["n_frames"] for t in trials)
    aggregate[joint] = dict(
        n_trials=len(trials), n_total_frames=n_frames,
        rmse_mean=round(np.mean(rmse_list), 4), rmse_std=round(np.std(rmse_list, ddof=1), 4),
        mae_mean=round(np.mean(mae_list), 4), mae_std=round(np.std(mae_list, ddof=1), 4),
        r_mean=round(np.mean(r_list), 6), r_std=round(np.std(r_list, ddof=1), 6),
        icc_mean=round(np.mean(icc_list), 6), icc_std=round(np.std(icc_list, ddof=1), 6),
        ba_bias_mean=round(np.mean(ba_list), 4),
        pct_within_0_5deg_mean=round(np.mean(pct05_list), 1),
        pct_within_1_0deg_mean=round(np.mean(pct10_list), 1),
    )

output = dict(description="Tier 1: Kinematic processing fidelity (SG smoothing vs raw IK)",
              pipeline="Savitzky-Golay (polyorder=3, window=fps/2 max 21)",
              data_source=str(TRIALS_DIR),
              aggregate=aggregate)

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"\n=== Tier 1 Validation Results ===")
for joint in JOINTS:
    a = aggregate.get(joint)
    if a is None: continue
    print(f"\n{joint}:")
    print(f"  Trials: {a['n_trials']}, Total frames: {a['n_total_frames']:,}")
    print(f"  RMSE: {a['rmse_mean']:.4f} +/- {a['rmse_std']:.4f} deg")
    print(f"  MAE:  {a['mae_mean']:.4f} +/- {a['mae_std']:.4f} deg")
    print(f"  ICC(2,1): {a['icc_mean']:.6f} +/- {a['icc_std']:.6f}")
    print(f"  Pearson r: {a['r_mean']:.6f} +/- {a['r_std']:.6f}")
    print(f"  BA bias: {a['ba_bias_mean']:.4f} deg")
    print(f"  <0.5deg: {a['pct_within_0_5deg_mean']:.1f}%, <1.0deg: {a['pct_within_1_0deg_mean']:.1f}%")

print(f"\nSaved: {OUTPUT_FILE}")
