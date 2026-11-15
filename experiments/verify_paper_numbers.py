"""
独立复核脚本 — 直接从原始 CSV 重算论文关键数字，不依赖任何既有 JSON。

用途：验证 main.tex 中 Tier 1/2/3 依赖的数字能否从原始数据复现。
"""
import os, glob, json, sys
import numpy as np
import pandas as pd

ROOT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
PEAK_THR = 150.0
ROM_LO, ROM_HI = 20.0, 85.0

def load_trial(d):
    kf = glob.glob(os.path.join(d, "*_kinematics.csv"))
    df = glob.glob(os.path.join(d, "*_dynamics.csv"))
    if not kf or not df:
        return None
    k = pd.read_csv(kf[0]); y = pd.read_csv(df[0])
    if "knee_angle_r" not in k.columns or "knee_angle_r" not in y.columns:
        return None
    n = min(len(k), len(y))
    ang = k["knee_angle_r"].values[:n].astype(float)
    gt  = -y["knee_angle_r"].values[:n].astype(float)   # OpenSim flexor+ -> clinical extensor+
    t   = k["time"].values[:n].astype(float)
    ok  = ~np.isnan(ang) & ~np.isnan(gt)
    if ok.sum() < 20:
        return None
    return dict(ang=ang[ok], gt=gt[ok], t=t[ok],
                rom=float(np.nanmax(ang) - np.nanmin(ang)),
                peak_gt=float(np.nanmax(np.abs(gt))))

# ---------- 1. 按 split 独立复算 trial 选择 ----------
print("="*84)
print("1. TRIAL SELECTION  (filter: ROM 20-85 deg, |peak GT| < 150 Nm)")
print("="*84)
splits = sorted([d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d))])
per_split = {}; grand = dict(n_all=0, n_pass=0, n_frames=0)
for s in splits:
    dirs = sorted(glob.glob(os.path.join(ROOT, s, "trial_*")))
    n_all = n_pass = n_frames = 0
    for d in dirs:
        r = load_trial(d)
        n_all += 1
        if r is None: continue
        if r["rom"] < ROM_LO or r["rom"] > ROM_HI: continue
        if r["peak_gt"] >= PEAK_THR: continue
        n_pass += 1; n_frames += len(r["gt"])
    per_split[s] = (n_all, n_pass, n_frames)
    grand["n_all"] += n_all; grand["n_pass"] += n_pass; grand["n_frames"] += n_frames
    print(f"  {s:14s} extracted={n_all:4d}  pass_filter={n_pass:4d}  frames={n_frames:7d}")

print(f"  {'ALL':14s} extracted={grand['n_all']:4d}  pass_filter={grand['n_pass']:4d}  frames={grand['n_frames']:7d}")
print()
print(f"  >>> PAPER CLAIM (eval = split0+1): 97 trials, 49,002 frames")
e0 = per_split.get("AB06_split0"); e1 = per_split.get("AB06_split1")
if e0 and e1:
    print(f"  >>> RECOMPUTED split0+1        : {e0[1]+e1[1]} trials, {e0[2]+e1[2]:,} frames")
t234 = sum(per_split[s][1] for s in ("AB06_split2","AB06_split3","AB06_split4") if s in per_split)
print(f"  >>> RECOMPUTED split2+3+4      : {t234} trials (training set)")
print(f"  >>> GBM metadata n_trials      : 358")
print(f"  >>> matches split2-4 alone?    : {t234 == 358}")
print(f"  >>> matches ALL splits?        : {grand['n_pass'] == 358}")

# ---------- 2. Ground-truth peak moment & phase statistics ----------
print()
print("="*84)
print("2. GROUND TRUTH knee moment (eval = split0+1, filtered)")
print("="*84)
peaks, means, frames = [], [], []
for s in ("AB06_split0","AB06_split1"):
    for d in sorted(glob.glob(os.path.join(ROOT, s, "trial_*"))):
        r = load_trial(d)
        if r is None: continue
        if r["rom"] < ROM_LO or r["rom"] > ROM_HI: continue
        if r["peak_gt"] >= PEAK_THR: continue
        peaks.append(r["peak_gt"]); means.append(float(np.mean(r["gt"]))); frames.append(len(r["gt"]))
peaks = np.array(peaks); means = np.array(means)
print(f"  n trials                = {len(peaks)}")
print(f"  total frames            = {frames and sum(frames):,}")
print(f"  trial-peak GT  (|max|)  = mean {peaks.mean():.1f} +/- {peaks.std(ddof=1):.1f} Nm   range {peaks.min():.1f}-{peaks.max():.1f}")
print(f"  trial-mean GT           = mean {means.mean():.1f} +/- {means.std(ddof=1):.1f} Nm")
print()
print(f"  >>> PAPER CLAIMS: peak_gt_mean = 75.9 Nm  |  frames = 49,002")
print(f"  >>> RECOMPUTED  : peak_gt_mean = {peaks.mean():.1f} Nm  |  frames = {sum(frames):,}")
