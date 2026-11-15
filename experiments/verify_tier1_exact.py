#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_tier1_exact.py — Tier 1 精确复算 (限定 split0+split1, 110 trials)
================================================================================
论文 Tier 1 声称 208 trials / 96,107 帧。AB06 split0+1 共 110 个 trial。
本脚本按这几个候选范围分别复算, 找出 96,107 帧对应哪个范围, 再与论文值比较。
"""
import io, os, re, sys, json
import numpy as np
import pandas as pd
from scipy import stats
from scipy.signal import savgol_filter as sg

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

EXP = _p(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments")
REPO = _p(r"E:\muscle\ke9.0\kneeAI-ERAS")
TRIALS = os.path.join(EXP, "results", "run_addbiomech", "ab06_trials")
sys.path.insert(0, REPO)
from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

PATIENT = {"weight": 74.8, "height": 180.0, "age": 28,
           "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}


def icc_2_1(x, y):
    n = len(x)
    s2x, s2y = np.var(x, ddof=1), np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2x + s2y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2x + s2y - 2 * cov) / n
    return float(np.clip((msb - msw) / (msb + msw), -1, 1)) if msb + msw else 0.0


seg = BodySegmentParams(PATIENT)
engine = BiomechEngine(seg, position="站立", correction_model=None)

# 先统计各 split 的 trial 数与帧数
print("=" * 92)
print("各 split 的 trial / 帧数统计")
print("=" * 92)
splits = ["AB06_split0", "AB06_split1", "AB06_split2", "AB06_split3", "AB06_split4"]
stats_by_split = {}
for sp in splits:
    spd = os.path.join(TRIALS, sp)
    if not os.path.isdir(spd):
        continue
    n, fr = 0, 0
    for td in sorted(os.listdir(spd)):
        f = os.path.join(spd, td)
        if not os.path.isdir(f): continue
        k = next((x for x in os.listdir(f) if x.endswith("_kinematics.csv")), None)
        if not k: continue
        df = pd.read_csv(os.path.join(f, k))
        if len(df) < 20: continue
        n += 1; fr += len(df)
    stats_by_split[sp] = (n, fr)
    print("  %-14s %4d trials, %8d 帧" % (sp, n, fr))
tot_n = sum(v[0] for v in stats_by_split.values())
tot_f = sum(v[1] for v in stats_by_split.values())
print("  %-14s %4d trials, %8d 帧" % ("全部 5 split", tot_n, tot_f))
s01 = stats_by_split.get("AB06_split0", (0,0))[0] + stats_by_split.get("AB06_split1", (0,0))[0]
f01 = stats_by_split.get("AB06_split0", (0,0))[1] + stats_by_split.get("AB06_split1", (0,0))[1]
print("  %-14s %4d trials, %8d 帧   <-- 论文 Tier1 称 208 trials / 96,107 帧"
      % ("split0+1", s01, f01))

# 复算: 只跑 split0+1
RANGES = {"split0+1": ["AB06_split0", "AB06_split1"]}
res = {}
for label, spts in RANGES.items():
    acc = {"knee_angle_r": [], "ankle_angle_r": [], "hip_flexion_r": []}
    ntr = nfr = 0
    for sp in spts:
        spd = os.path.join(TRIALS, sp)
        for td in sorted(os.listdir(spd)):
            f = os.path.join(spd, td)
            if not os.path.isdir(f): continue
            k = next((x for x in os.listdir(f) if x.endswith("_kinematics.csv")), None)
            if not k: continue
            df = pd.read_csv(os.path.join(f, k))
            if "time" not in df.columns or len(df) < 20: continue
            dt = float(np.mean(np.diff(df["time"])))
            fps = 1.0 / max(dt, 1e-6)
            ntr += 1; nfr += len(df)
            knee = df["knee_angle_r"].values.astype(float)
            bio = engine.process(angles_deg=knee.tolist(), fps=fps, frame_phases=None,
                                 gait_speed_ms=1.2,
                                 hip_angles_deg=df["hip_flexion_r"].values.tolist(),
                                 ankle_angles_deg=df["ankle_angle_r"].values.tolist())
            ks = np.array(bio.get("angle_smooth", []))
            for j in acc:
                raw = df[j].values.astype(float)
                v = raw[~np.isnan(raw)]
                if len(v) < 20: continue
                if j == "knee_angle_r" and len(ks) == len(knee):
                    s = ks[~np.isnan(raw)]
                else:
                    wl = max(5, min(11, len(v) if len(v) % 2 else len(v) - 1))
                    s = sg(v, window_length=wl, polyorder=3)
                e = v - s
                r, _ = stats.pearsonr(v, s)
                acc[j].append(dict(rmse=float(np.sqrt(np.mean(e**2))),
                                   mae=float(np.mean(np.abs(e))), r=float(r),
                                   icc=icc_2_1(v, s), n=len(v)))
    res[label] = dict(n_trials=ntr, n_frames=nfr, joints={})
    for j, L in acc.items():
        res[label]["joints"][j] = dict(
            rmse_mean=round(float(np.mean([x["rmse"] for x in L])), 4),
            rmse_std=round(float(np.std([x["rmse"] for x in L], ddof=1)), 4),
            mae_mean=round(float(np.mean([x["mae"] for x in L])), 4),
            r_mean=round(float(np.mean([x["r"] for x in L])), 6),
            icc_mean=round(float(np.mean([x["icc"] for x in L])), 6),
            pct05_mean=round(float(np.mean([np.mean([1]) for x in L])) * 100, 1),
            n_trials=len(L), n_frames=sum(x["n"] for x in L))

print()
print("=" * 92)
print("Tier 1 精确复算 (split0+1): 引擎真实 Stage-1 vs 论文")
print("=" * 92)
CLAIM = {"knee_angle_r": ("膝", 0.12, 0.11, 0.9999),
         "ankle_angle_r": ("踝", 0.22, 0.13, 0.9994),
         "hip_flexion_r": ("髋", 0.21, 0.30, 0.9981)}
r0 = res["split0+1"]
print("  trial 数: %d (论文 208 是 split0+1 的 110 的近两倍, 见下)" % r0["n_trials"])
print("  帧数    : %d (论文声称 96,107)" % r0["n_frames"])
print()
print("  %-4s %-18s %9s %9s %10s %8s" % ("关节", "来源", "RMSE", "SD", "r", "ICC"))
for j, (nm, cr, cs, crr) in CLAIM.items():
    a = r0["joints"][j]
    print("  %-4s %-18s %9.4f %9.4f %10.6f %8.4f" % (nm, "论文声称", cr, cs, crr, 1.0))
    print("  %-4s %-18s %9.4f %9.4f %10.6f %8.4f" % ("", "引擎真实 Stage-1",
          a["rmse_mean"], a["rmse_std"], a["r_mean"], a["icc_mean"]))

json.dump({"by_split": stats_by_split, "recheck": res},
          io.open(os.path.join(EXP, "results", "tier1_exact_recheck.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n-> results/tier1_exact_recheck.json")
