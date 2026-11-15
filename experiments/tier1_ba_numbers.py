#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tier1_ba_numbers.py — 补齐 Tier 1 的 Bland-Altman 与百分比指标 (引擎口径)
================================================================================
输出: 各关节的 BA 偏倚、LoA、<0.5°、<1.0°、<0.1° 占比 (208 trials)
"""
import io, os, json
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter as sg

TRIALS = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\tier1_ba_208.json"
SPLITS = ["AB06_split1", "AB06_split2"]
JOINTS = ["knee_angle_r", "ankle_angle_r", "hip_flexion_r"]
CN = {"knee_angle_r": "膝", "ankle_angle_r": "踝", "hip_flexion_r": "髋"}

# 逐 trial 的偏倚集合 (与既有 JSON 一致的做法: 先逐 trial, 再取均值)
per_trial = {j: [] for j in JOINTS}
pooled_err = {j: [] for j in JOINTS}

for sp in SPLITS:
    spd = os.path.join(TRIALS, sp)
    if not os.path.isdir(spd):
        continue
    for td in sorted(os.listdir(spd)):
        f = os.path.join(spd, td)
        if not os.path.isdir(f):
            continue
        k = next((x for x in os.listdir(f) if x.endswith("_kinematics.csv")), None)
        if not k:
            continue
        df = pd.read_csv(os.path.join(f, k))
        if "time" not in df.columns or len(df) < 20:
            continue
        for j in JOINTS:
            v = df[j].values.astype(float)
            v = v[~np.isnan(v)]
            if len(v) < 20:
                continue
            wl = max(5, min(11, len(v) if len(v) % 2 else len(v) - 1))
            e = v - sg(v, window_length=wl, polyorder=3)   # raw - smoothed
            per_trial[j].append(dict(
                bias=float(np.mean(e)), sd=float(np.std(e, ddof=1)),
                pct05=float(np.mean(np.abs(e) < 0.5) * 100),
                pct10=float(np.mean(np.abs(e) < 1.0) * 100),
                pct01=float(np.mean(np.abs(e) < 0.1) * 100),
                n=len(e)))
            pooled_err[j].append(e)

print("=" * 96)
print("Tier 1 Bland-Altman 与误差占比 (引擎口径, AB06 split1+split2, 208 trials)")
print("=" * 96)
res = {}
for j in JOINTS:
    L = per_trial[j]
    bias_m = float(np.mean([x["bias"] for x in L]))
    bias_s = float(np.std([x["bias"] for x in L], ddof=1))
    sd_m = float(np.mean([x["sd"] for x in L]))
    lo = bias_m - 1.96 * sd_m
    hi = bias_m + 1.96 * sd_m
    p05 = float(np.mean([x["pct05"] for x in L]))
    p10 = float(np.mean([x["pct10"] for x in L]))
    p01 = float(np.mean([x["pct01"] for x in L]))
    res[j] = dict(bias_mean=round(bias_m, 5), bias_sd=round(bias_s, 5),
                  sd_mean=round(sd_m, 5),
                  loa_lower=round(lo, 5), loa_upper=round(hi, 5),
                  pct_lt_0_5=round(p05, 2), pct_lt_1_0=round(p10, 2),
                  pct_lt_0_1=round(p01, 2), n_trials=len(L))
    print("\n  %s:" % CN[j])
    print("    BA 偏倚 = %+.5f° (逐 trial 偏倚 SD %.5f)" % (bias_m, bias_s))
    print("    逐 trial 误差 SD 均值 = %.5f°  -> 95%% LoA = [%.5f, %.5f]"
          % (sd_m, lo, hi))
    print("    |误差| < 0.1° : %.1f%%" % p01)
    print("    |误差| < 0.5° : %.1f%%" % p05)
    print("    |误差| < 1.0° : %.1f%%" % p10)

json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n-> %s" % OUT)
