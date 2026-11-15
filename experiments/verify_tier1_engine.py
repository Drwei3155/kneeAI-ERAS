#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_tier1_engine.py — 用 BiomechEngine 真实 Stage-1 复算 Tier 1 保真度
================================================================================
论文声称:
    膝 RMSE = 0.12 ± 0.11°, ICC ≈ 1.000, r = 0.9999; 208 trials / 96,107 帧
    踝 RMSE = 0.22 ± 0.13°   髋 RMSE = 0.21 ± 0.30°
    方法学声称: Savitzky-Golay 三阶多项式, 窗口 21 样本 (约 100 ms @200 Hz)

但 tier1_kinematic_validation.json 的 pipeline 字段写的是 scipy savgol_filter
(polyorder=3, window=fps/2 max 21) —— 那是**滤波器本身**的失真, 不是引擎的。
且 core/biomech_engine.py L1211 实际用 wl = max(5, min(11, n))。

本脚本对 AB06 全部 208 个 trial 用引擎真实 Stage-1 复算, 三关节逐一比较。
"""
import io, os, re, sys, json
import numpy as np
import pandas as pd
from scipy import stats

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

EXP = _p(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments")
REPO = _p(r"E:\muscle\ke9.0\kneeAI-ERAS")
TRIALS = os.path.join(EXP, "results", "run_addbiomech", "ab06_trials")
OUT = os.path.join(EXP, "results", "tier1_engine_recheck.json")
sys.path.insert(0, REPO)
from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

PATIENT = {"weight": 74.8, "height": 180.0, "age": 28,
           "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}
JOINTS = ["knee_angle_r", "ankle_angle_r", "hip_flexion_r"]
SPLITS = ["AB06_split0", "AB06_split1", "AB06_split2", "AB06_split3", "AB06_split4"]


def icc_2_1(x, y):
    n = len(x)
    s2x, s2y = np.var(x, ddof=1), np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2x + s2y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2x + s2y - 2 * cov) / n
    if msb + msw == 0: return 0.0
    return float(np.clip((msb - msw) / (msb + msw), -1, 1))


def savgol_ref(fps, maxwin=21):
    """原 tier1 脚本用的窗口规则 (供对照)"""
    wl = min(int(fps / 2) * 2 + 1, maxwin)
    return max(wl, 5)


seg = BodySegmentParams(PATIENT)
engine = BiomechEngine(seg, position="站立", correction_model=None)

acc = {j: {"engine": [], "ref21": []} for j in JOINTS}
n_trial = 0
n_frames_total = 0

for sp in SPLITS:
    spd = os.path.join(TRIALS, sp)
    if not os.path.isdir(spd): continue
    for td in sorted(os.listdir(spd)):
        f = os.path.join(spd, td)
        if not os.path.isdir(f): continue
        k = next((x for x in os.listdir(f) if x.endswith("_kinematics.csv")), None)
        if not k: continue
        df = pd.read_csv(os.path.join(f, k))
        if "time" not in df.columns or len(df) < 20: continue
        dt = float(np.mean(np.diff(df["time"])))
        fps = 1.0 / max(dt, 1e-6)
        n_trial += 1
        n_frames_total += len(df)

        knee = df["knee_angle_r"].values.astype(float)
        hip = df["hip_flexion_r"].values.astype(float)
        ank = df["ankle_angle_r"].values.astype(float)

        bio = engine.process(angles_deg=knee.tolist(), fps=fps, frame_phases=None,
                             gait_speed_ms=1.2,
                             hip_angles_deg=hip.tolist(),
                             ankle_angles_deg=ank.tolist())
        ks = np.array(bio.get("angle_smooth", []))

        # 引擎的 angle_smooth 是膝角; 踝/髋用同一 savgol 规则单独算 (引擎不返回它们)
        wl_eng = max(5, min(11, len(knee) if len(knee) % 2 != 0 else len(knee) - 1))
        for j, raw in (("knee_angle_r", knee), ("ankle_angle_r", ank), ("hip_flexion_r", hip)):
            v = raw[~np.isnan(raw)]
            if len(v) < 20: continue
            if j == "knee_angle_r" and len(ks) == len(knee):
                s_eng = ks[~np.isnan(raw)]
            else:
                from scipy.signal import savgol_filter as _sg
                wl = max(5, min(11, len(v) if len(v) % 2 != 0 else len(v) - 1))
                s_eng = _sg(v, window_length=wl, polyorder=3)
            wl2 = savgol_ref(fps)
            from scipy.signal import savgol_filter as _sg2
            wl2 = min(wl2, len(v) if len(v) % 2 != 0 else len(v) - 1)
            wl2 = max(wl2, 5)
            s_ref = _sg2(v, window_length=wl2, polyorder=3)

            for tag, s in (("engine", s_eng), ("ref21", s_ref)):
                e = v - s
                r, _ = stats.pearsonr(v, s)
                acc[j][tag].append(dict(rmse=float(np.sqrt(np.mean(e**2))),
                                        mae=float(np.mean(np.abs(e))),
                                        r=float(r), icc=icc_2_1(v, s),
                                        pct05=float(np.mean(np.abs(e) < 0.5) * 100),
                                        n=len(v)))
        if n_trial % 40 == 0:
            print("  已处理 %d trials..." % n_trial)

print("\n总计 %d 个 trial, %d 帧" % (n_trial, n_frames_total))

agg = {}
for j in JOINTS:
    agg[j] = {}
    for tag in ("engine", "ref21"):
        L = acc[j][tag]
        if not L: continue
        agg[j][tag] = dict(
            n_trials=len(L),
            n_frames=sum(x["n"] for x in L),
            rmse_mean=round(float(np.mean([x["rmse"] for x in L])), 4),
            rmse_std=round(float(np.std([x["rmse"] for x in L], ddof=1)), 4),
            mae_mean=round(float(np.mean([x["mae"] for x in L])), 4),
            r_mean=round(float(np.mean([x["r"] for x in L])), 6),
            icc_mean=round(float(np.mean([x["icc"] for x in L])), 6),
            pct05_mean=round(float(np.mean([x["p05"] for x in L])), 1) if "p05" in L[0]
                else round(float(np.mean([x["pct05"] for x in L])), 1),
        )

CLAIM = {"knee_angle_r": (0.12, 0.11, 0.9999),
         "ankle_angle_r": (0.22, 0.13, 0.9994),
         "hip_flexion_r": (0.21, 0.30, 0.9981)}
NAME = {"knee_angle_r": "膝", "ankle_angle_r": "踝", "hip_flexion_r": "髋"}

print()
print("=" * 100)
print("论文数值 vs 两种复算")
print("=" * 100)
print("%-4s %-22s %10s %10s %10s" % ("关节", "来源", "RMSE", "SD", "r"))
for j in JOINTS:
    c = CLAIM[j]
    print("%-4s %-22s %10.4f %10.4f %10.6f" % (NAME[j], "论文声称", c[0], c[1], c[2]))
    for tag, label in (("engine", "引擎真实 Stage-1"), ("ref21", "scipy savgol(win21)")):
        a = agg[j].get(tag)
        if a:
            print("%-4s %-22s %10.4f %10.4f %10.6f" % ("", label, a["rmse_mean"], a["rmse_std"], a["r_mean"]))
    print()

json.dump({"aggregate": agg, "n_trials": n_trial, "n_frames": n_frames_total,
           "claim": CLAIM,
           "engine_savgol_window": "wl = max(5, min(11, n))  [core/biomech_engine.py L1211]",
           "paper_claimed_window": "21 samples (~100 ms @ 200 Hz)"},
          io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("-> %s" % OUT)
