#!/usr/bin/env python3
"""在验证管线内追踪GBM校正效果。"""
import pickle, sys, json
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.biomech_engine import BiomechEngine, BodySegmentParams

# 用验证脚本完全相同的患者参数
patient = {"weight": 72.0, "height": 175.0, "age": 28,
           "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}
seg = BodySegmentParams(patient)
engine_with = BiomechEngine(seg, position="站立", correction_model="core/models/gbm_correction.pkl")
engine_without = BiomechEngine(seg, position="站立")

# 扫描所有AB06_split1 walking trial
trial_root = Path("experiments/results/run_addbiomech/ab06_trials/AB06_split1")
rmse_with_list = []
rmse_without_list = []
n_trials = 0

for trial_dir in sorted(trial_root.glob("trial_*")):
    kin_files = sorted(trial_dir.glob("*kinematics*.csv"))
    dyn_files = sorted(trial_dir.glob("*dynamics*.csv"))
    if not kin_files or not dyn_files:
        continue

    dfk = pd.read_csv(kin_files[0])
    dfd = pd.read_csv(dyn_files[0])
    angle = dfk["knee_angle_r"].values
    torque_gt = -dfd["knee_angle_r"].values
    t = dfk["time"].values
    fps = 1.0 / max(np.mean(np.diff(t)), 0.0001)

    # 应用验证脚本同样的过滤条件
    if np.max(np.abs(torque_gt)) >= 150:
        continue
    rom = float(np.max(angle) - np.min(angle))
    if rom < 20 or rom > 85:
        continue

    hip = dfk.get("hip_flexion_r", pd.Series(np.zeros(len(dfk)))).values
    ankle = dfk.get("ankle_angle_r", pd.Series(np.zeros(len(dfk)))).values

    rw = engine_with.process(angles_deg=angle.tolist(), fps=fps, gait_speed_ms=1.2,
                              hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist())
    rwo = engine_without.process(angles_deg=angle.tolist(), fps=fps, gait_speed_ms=1.2,
                                 hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist())

    tw = np.array(rw["torque_net"])
    two = np.array(rwo["torque_net"])
    min_l = min(len(tw), len(two), len(torque_gt))
    rmse_w = float(np.sqrt(np.mean((tw[:min_l] - torque_gt[:min_l])**2)))
    rmse_wo = float(np.sqrt(np.mean((two[:min_l] - torque_gt[:min_l])**2)))

    rmse_with_list.append(rmse_w)
    rmse_without_list.append(rmse_wo)
    n_trials += 1

    if n_trials <= 5:
        corr_mean = float((tw[:min_l] - two[:min_l]).mean())
        print(f"  trial_{n_trials-1}: RMSE_with={rmse_w:.1f}, RMSE_without={rmse_wo:.1f}, "
              f"corr_mean={corr_mean:.1f}, identical={np.allclose(tw, two, atol=1e-10)}")

print(f"\n{'='*60}")
print(f"  {n_trials} walking trials (AB06_split1)")
print(f"  WITH correction:    RMSE = {np.mean(rmse_with_list):.2f} ± {np.std(rmse_with_list, ddof=1):.2f} N·m")
print(f"  WITHOUT correction: RMSE = {np.mean(rmse_without_list):.2f} ± {np.std(rmse_without_list, ddof=1):.2f} N·m")
print(f"  Improvement:        {np.mean(rmse_without_list) - np.mean(rmse_with_list):.2f} N·m")
print(f"{'='*60}")
