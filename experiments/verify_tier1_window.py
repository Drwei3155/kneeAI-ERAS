#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_tier1_window.py — 复核原口径, 并做窗口长度扫描
================================================================================
待答问题:
  (1) 原 tier1 脚本口径 (scipy savgol, win=min(fps/2*2+1, 21)) 在 split1+split2
      上能否复现 JSON 中的 0.1225 / 0.2211 / 0.2081 ?
  (2) 论文声称的 0.12 / 0.22 / 0.21 对应哪个窗口?
  (3) 引擎实际口径 (win<=11) 给出多少?
"""
import io, os, re, sys, json
import numpy as np
import pandas as pd
from scipy import stats
from scipy.signal import savgol_filter as sg

TRIALS = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
STORED = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\tier1_kinematic_validation.json"
OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\tier1_window_scan.json"

JOINTS = ["knee_angle_r", "ankle_angle_r", "hip_flexion_r"]


def icc_2_1(x, y):
    n = len(x)
    s2x, s2y = np.var(x, ddof=1), np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2x + s2y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2x + s2y - 2 * cov) / n
    return float(np.clip((msb - msw) / (msb + msw), -1, 1)) if msb + msw else 0.0


def load(splits):
    out = []
    for sp in splits:
        spd = os.path.join(TRIALS, sp)
        if not os.path.isdir(spd): continue
        for td in sorted(os.listdir(spd)):
            f = os.path.join(spd, td)
            if not os.path.isdir(f): continue
            k = next((x for x in os.listdir(f) if x.endswith("_kinematics.csv")), None)
            if not k: continue
            df = pd.read_csv(os.path.join(f, k))
            if "time" not in df.columns or len(df) < 20: continue
            out.append((sp, td, df))
    return out


stored = json.load(io.open(STORED, encoding="utf-8"))
print("=" * 96)
print("存储的 tier1_kinematic_validation.json")
print("=" * 96)
for j in JOINTS:
    a = stored["aggregate"][j]
    print("  %-16s trials=%d frames=%d RMSE=%.4f±%.4f r=%.6f"
          % (j, a["n_trials"], a["n_total_frames"], a["rmse_mean"], a["rmse_std"], a["r_mean"]))

for label, splits in (("split1+split2 (208 trials, 与 JSON 规模一致)", ["AB06_split1", "AB06_split2"]),
                      ("split0+split1 (110 trials, Tier2 域)", ["AB06_split0", "AB06_split1"])):
    print()
    print("=" * 96)
    print(label)
    print("=" * 96)
    data = load(splits)
    nf = sum(len(d) for _, _, d in data)
    print("  trials=%d  frames=%d" % (len(data), nf))

    for mode in ("orig", "engine"):
        acc = {j: [] for j in JOINTS}
        for sp, td, df in data:
            dt = float(np.mean(np.diff(df["time"])))
            fps = 1.0 / max(dt, 1e-6)
            for j in JOINTS:
                v = df[j].values.astype(float)
                v = v[~np.isnan(v)]
                if len(v) < 20: continue
                if mode == "orig":
                    wl = min(int(fps / 2) * 2 + 1, 21)
                    wl = max(wl, 5)
                else:
                    wl = max(5, min(11, len(v) if len(v) % 2 else len(v) - 1))
                wl = min(wl, len(v) if len(v) % 2 else len(v) - 1)
                wl = max(wl, 5)
                s = sg(v, window_length=wl, polyorder=3)
                acc[j].append(float(np.sqrt(np.mean((v - s) ** 2))))
        tag = "原口径 savgol(win=min(fps/2*2+1,21))" if mode == "orig" else "引擎口径 savgol(win<=11)"
        print("  %-34s" % tag, end="")
        for j in JOINTS:
            print("  %s=%.4f" % ({"knee_angle_r": "膝", "ankle_angle_r": "踝",
                                  "hip_flexion_r": "髋"}[j], np.mean(acc[j])), end="")
        print()

print()
print("=" * 96)
print("窗口长度扫描 (split0+1, 膝角) —— 看论文值对应哪个窗口")
print("=" * 96)
data = load(["AB06_split0", "AB06_split1"])
print("  %-8s %10s" % ("window", "膝 RMSE"))
scan = {}
for wl in (5, 7, 9, 11, 13, 15, 17, 19, 21, 25, 31):
    vals = []
    for sp, td, df in data:
        v = df["knee_angle_r"].values.astype(float)
        v = v[~np.isnan(v)]
        if len(v) < wl + 2: continue
        w = wl if wl % 2 else wl + 1
        w = min(w, len(v) if len(v) % 2 else len(v) - 1)
        s = sg(v, window_length=w, polyorder=3)
        vals.append(float(np.sqrt(np.mean((v - s) ** 2))))
    scan[wl] = float(np.mean(vals))
    mark = ""
    if abs(scan[wl] - 0.12) < 0.006: mark = "   <-- 接近论文值 0.12"
    print("  %-8d %10.4f%s" % (wl, scan[wl], mark))
print("  引擎实际用: max(5, min(11, n)) = %s -> %.4f" % (
    "11 (n>=11)", scan.get(11, float('nan'))))

json.dump({"stored": {j: stored["aggregate"][j] for j in JOINTS}, "window_scan_knee": scan},
          io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n-> %s" % OUT)
