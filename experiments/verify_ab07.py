"""独立复核 AB07 数字（直接从原始 CSV 重算）。"""
import os, glob
import numpy as np, pandas as pd

ROOT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab07_trials"
PEAK_THR, ROM_LO, ROM_HI = 150.0, 20.0, 85.0

def load(d):
    kf = glob.glob(os.path.join(d, "*_kinematics.csv")); df = glob.glob(os.path.join(d, "*_dynamics.csv"))
    if not kf or not df: return None
    k = pd.read_csv(kf[0]); y = pd.read_csv(df[0])
    if "knee_angle_r" not in k.columns or "knee_angle_r" not in y.columns: return None
    n = min(len(k), len(y))
    ang = k["knee_angle_r"].values[:n].astype(float)
    gt  = -y["knee_angle_r"].values[:n].astype(float)
    ok = ~np.isnan(ang) & ~np.isnan(gt)
    if ok.sum() < 20: return None
    return dict(rom=float(np.nanmax(ang)-np.nanmin(ang)), peak=float(np.nanmax(np.abs(gt))),
                nf=int(ok.sum()), mean=float(np.mean(gt[ok])))

print("="*88); print("AB07 — 独立复算（原始 CSV）"); print("="*88)
splits = sorted([d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT,d))])
print(f"  发现 split 目录: {splits}")
pass_t, all_t, frames, peaks, means, nfs = 0, 0, 0, [], [], []
for s in splits:
    n_all = n_pass = nf_sum = 0
    for d in sorted(glob.glob(os.path.join(ROOT, s, "trial_*"))):
        r = load(d); n_all += 1
        if r is None: continue
        if r["rom"] < ROM_LO or r["rom"] > ROM_HI: continue
        if r["peak"] >= PEAK_THR: continue
        n_pass += 1; nf_sum += r["nf"]
        peaks.append(r["peak"]); means.append(r["mean"]); nfs.append(r["nf"])
    pass_t += n_pass; all_t += n_all; frames += nf_sum
    print(f"  {s:14s} extracted={n_all:4d}  pass_filter={n_pass:4d}  frames={nf_sum:7d}")

print(f"  {'TOTAL':14s} extracted={all_t:4d}  pass_filter={pass_t:4d}  frames={frames:7d}")
peaks = np.array(peaks); nfs = np.array(nfs)
print()
print(f"  >>> 论文声明 (AB07): 95 trials, 169,461 frames, peak GT 62.8 N·m, RMSE 46.01, r 0.079, WAI 0.995")
print(f"  >>> 复算            : {pass_t} trials, {frames:,} frames, peak GT {peaks.mean():.1f} N·m")
print()
print(f"  trial 长度: 均值 {nfs.mean():.0f} 帧, 中位 {np.median(nfs):.0f}, 范围 {nfs.min()}–{nfs.max()}")
print(f"  对应时长(@200Hz): 均值 {nfs.mean()/200:.1f}s, 范围 {nfs.min()/200:.1f}–{nfs.max()/200:.1f}s")
print()
# AB06 对照
ROOT6 = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
nf6 = []
for s in ("AB06_split0","AB06_split1"):
    for d in sorted(glob.glob(os.path.join(ROOT6, s, "trial_*"))):
        r = load(d)
        if r and ROM_LO <= r["rom"] <= ROM_HI and r["peak"] < PEAK_THR: nf6.append(r["nf"])
nf6 = np.array(nf6)
print(f"  AB06 对照: {len(nf6)} trials, trial 长度 均值 {nf6.mean():.0f} 帧 ({nf6.mean()/200:.1f}s), 范围 {nf6.min()}–{nf6.max()}")
print(f"  >>> AB06 平均 trial 长度 {nf6.mean()/nfs.mean():.2f}× AB07")
