#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tier1_final_numbers.py — 按引擎真实 Stage-1 口径复算 Tier 1 并冻结数值
================================================================================
口径: Savitzky-Golay, polyorder=3, window = max(5, min(11, n))  (与
      core/biomech_engine.py L1211 一致)
范围: AB06 split1 (57 个平地步行) + split2 (151 个坡道) = 208 trials / 96,107 帧
      (与既有 tier1_kinematic_validation.json 的规模一致, 唯一精确匹配的组合)
输出: results/tier1_engine_208.json  —— 供三稿统一引用
"""
import io, os, re, sys, json
import numpy as np
import pandas as pd
from scipy import stats
from scipy.signal import savgol_filter as sg

TRIALS = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\tier1_engine_208.json"
WINDOW = "max(5, min(11, n)), polyorder=3"
SPLITS = ["AB06_split1", "AB06_split2"]
JOINTS = ["knee_angle_r", "ankle_angle_r", "hip_flexion_r"]
CN = {"knee_angle_r": "膝", "ankle_angle_r": "踝", "hip_flexion_r": "髋"}


def icc_2_1(x, y):
    n = len(x)
    s2x, s2y = np.var(x, ddof=1), np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2x + s2y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2x + s2y - 2 * cov) / n
    return float(np.clip((msb - msw) / (msb + msw), -1, 1)) if msb + msw else 0.0


def eng_window(n):
    return max(5, min(11, n if n % 2 else n - 1))


acc = {j: [] for j in JOINTS}
n_trial = n_frame = 0
win_used = {}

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
        dt = float(np.mean(np.diff(df["time"])))
        fps = 1.0 / max(dt, 1e-6)
        n_trial += 1
        n_frame += len(df)
        for j in JOINTS:
            v = df[j].values.astype(float)
            v = v[~np.isnan(v)]
            if len(v) < 20:
                continue
            wl = eng_window(len(v))
            win_used[wl] = win_used.get(wl, 0) + 1
            s = sg(v, window_length=wl, polyorder=3)
            e = v - s
            r, _ = stats.pearsonr(v, s)
            acc[j].append(dict(
                rmse=float(np.sqrt(np.mean(e ** 2))),
                mae=float(np.mean(np.abs(e))),
                maxerr=float(np.max(np.abs(e))),
                r=float(r),
                icc=icc_2_1(v, s),
                pct05=float(np.mean(np.abs(e) < 0.5) * 100),
                pct10=float(np.mean(np.abs(e) < 1.0) * 100),
                n=len(v), fps=fps))

print("=" * 96)
print("Tier 1 引擎真实口径复算 (AB06 split1+split2)")
print("=" * 96)
print("  trials = %d   frames = %d" % (n_trial, n_frame))
print("  窗口长度使用分布: %s" % dict(sorted(win_used.items())))

agg = {}
for j in JOINTS:
    L = acc[j]
    rl = [x["rmse"] for x in L]
    agg[j] = dict(
        n_trials=len(L), n_frames=sum(x["n"] for x in L),
        rmse_mean=round(float(np.mean(rl)), 4),
        rmse_std=round(float(np.std(rl, ddof=1)), 4),
        mae_mean=round(float(np.mean([x["mae"] for x in L])), 4),
        mae_std=round(float(np.std([x["mae"] for x in L], ddof=1)), 4),
        r_mean=round(float(np.mean([x["r"] for x in L])), 6),
        r_std=round(float(np.std([x["r"] for x in L], ddof=1)), 6),
        icc_mean=round(float(np.mean([x["icc"] for x in L])), 6),
        pct_within_0_5deg_mean=round(float(np.mean([x["pct05"] for x in L])), 1),
        pct_within_1_0deg_mean=round(float(np.mean([x["pct10"] for x in L])), 1),
        pool_rmse=round(float(np.sqrt(np.mean([x["rmse"] ** 2 * x["n"] for x in L]
                                              + [0]) / sum(x["n"] for x in L))), 4),
    )

print()
print("  %-4s %10s %10s %10s %10s %12s %10s %10s"
      % ("关节", "RMSE", "SD", "MAE", "r", "ICC", "<0.5°", "<1.0°"))
for j in JOINTS:
    a = agg[j]
    print("  %-4s %10.4f %10.4f %10.4f %10.6f %12.6f %9.1f%% %9.1f%%"
          % (CN[j], a["rmse_mean"], a["rmse_std"], a["mae_mean"],
             a["r_mean"], a["icc_mean"],
             a["pct_within_0_5deg_mean"], a["pct_within_1_0deg_mean"]))

CLAIM = {"knee_angle_r": 0.12, "ankle_angle_r": 0.22, "hip_flexion_r": 0.21}
print()
print("  与论文声称值对比 (论文 / 引擎真实):")
for j in JOINTS:
    print("    %s : %.2f  ->  %.4f   (论文偏保守 %.0f%%)"
          % (CN[j], CLAIM[j], agg[j]["rmse_mean"],
             100 * (CLAIM[j] - agg[j]["rmse_mean"]) / CLAIM[j]))

json.dump({"scope": {"splits": SPLITS, "trials": n_trial, "frames": n_frame,
                     "composition": "57 level-ground walking (split1) + 151 ramp (split2)"},
           "window": WINDOW, "window_usage": win_used,
           "aggregate": agg, "paper_claimed_rmse": CLAIM},
          io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n-> %s" % OUT)
