# -*- coding: utf-8 -*-
"""check_constant_predictor.py — 常数预测器的口径核验"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
TRIALS = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
EVAL = ["AB06_split0", "AB06_split1"]

gt_all, per_trial = [], []
for kf in sorted(TRIALS.rglob("*_kinematics.csv")):
    if kf.parent.parent.name not in EVAL:
        continue
    dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
    gt = -pd.read_csv(dyn)["knee_angle_r"].values.astype(float)
    if len(gt) < 20 or np.max(np.abs(gt)) > 150:
        continue
    gt = gt[~np.isnan(gt) & (gt != 0)]
    gt_all.append(gt)
    per_trial.append(gt)

gt = np.concatenate(gt_all)
print("frames:", len(gt))
print("mean %.4f  sd(ddof=0) %.4f  sd(ddof=1) %.4f  rms %.4f" %
      (gt.mean(), gt.std(ddof=0), gt.std(ddof=1), np.sqrt(np.mean(gt ** 2))))
print("RMSE of global constant predictor =", round(gt.std(ddof=0), 3))

# 逐 trial 常数（oracle，不可部署）
rmse_per_trial_const = np.sqrt(np.mean([np.mean((np.mean(g) - g) ** 2) for g in per_trial]))
# 池化后的等价：对每个 trial 用其自身均值
errs = np.concatenate([(np.mean(g) - g) for g in per_trial])
print("RMSE of per-trial constant predictor =", round(float(np.sqrt(np.mean(errs ** 2))), 3))
