"""
诊断：当前引擎 + 当前模型 是否与 final_analysis.json 的 ols_slope/rmse 一致？
若一致 -> 图脚本仅需改数据源；若不一致 -> 图与 JSON 有一个是错的。
"""
import os, sys, glob, json
import numpy as np, pandas as pd
from scipy import stats

PROJ = r"E:\muscle\ke9.0\kneeAI-ERAS"
sys.path.insert(0, PROJ)
from core.biomech_engine import BiomechEngine, BodySegmentParams

TRIALS = os.path.join(PROJ, "experiments", "results", "run_addbiomech", "ab06_trials")
MODEL  = os.path.join(PROJ, "core", "models", "gbm_correction_heldout.pkl")
J = json.load(open(os.path.join(PROJ, "experiments", "results", "final_analysis.json"), encoding="utf-8"))

PATIENT = {"weight":74.8,"height":180.0,"age":28,"gender":"男","weeks_post_op":52.0,"surgery_type":"其他"}

def run(use_model, limit=None, splits=("AB06_split0","AB06_split1")):
    est_all, gt_all, rmse_l, r_l = [], [], [], []
    files = []
    for s in splits:
        files += sorted(glob.glob(os.path.join(TRIALS, s, "trial_*", "*_kinematics.csv")))
    if limit: files = files[:limit]
    for kf in files:
        dyn = kf.replace("_kinematics.csv","_dynamics.csv")
        if not os.path.exists(dyn): continue
        k = pd.read_csv(kf); d = pd.read_csv(dyn)
        if "knee_angle_r" not in k.columns: continue
        dt = float(np.mean(np.diff(k["time"]))) if len(k)>1 else 0.005
        fps = 1.0/max(dt,1e-4)
        seg = BodySegmentParams(PATIENT)
        eng = BiomechEngine(seg, position="站立",
                            correction_model=(MODEL if use_model else None))
        bio = eng.process(angles_deg=k["knee_angle_r"].values.tolist(), fps=fps)
        e = np.array(bio.get("torque_net", []))
        n = min(len(e), len(d))
        e = e[:n]; g = -d["knee_angle_r"].values[:n].astype(float)
        m = ~np.isnan(e) & ~np.isnan(g) & (g != 0)
        e, g = e[m], g[m]
        if len(e) < 20: continue
        if np.max(np.abs(g)) > 150: continue
        rmse_l.append(float(np.sqrt(np.mean((e-g)**2))))
        r_l.append(float(stats.pearsonr(e,g)[0]))
        est_all.extend(e.tolist()); gt_all.extend(g.tolist())
    est_all = np.array(est_all); gt_all = np.array(gt_all)
    sl, ic, *_ = stats.linregress(gt_all, est_all)
    return dict(n_trials=len(rmse_l), rmse=float(np.mean(rmse_l)) if rmse_l else None,
                r=float(np.mean(r_l)) if r_l else None,
                slope=float(sl), intercept=float(ic), n_frames=len(est_all))

print("="*84)
print("DIAGNOSTIC — 当前引擎 vs final_analysis.json")
print("="*84)
jf, jt, jb = J["pooled_frame_level"], J["trial_level"], J["baseline_no_gbm"]
print(f"\n[JSON 权威值]")
print(f"  GBM   : ols_slope={jf['ols_slope']:.4f}  intercept={jf['ols_intercept']:.2f}  "
      f"pooled_RMSE={jf['rmse_Nm']:.3f}  trial_RMSE={jt['rmse_mean_Nm']:.3f}  r={jt['pearson_r_mean']:.4f}")
print(f"  baseline: trial_RMSE={jb['rmse_mean_Nm']:.3f}  r={jb['pearson_r_mean']:.4f}  peak_est={jb['peak_est_mean_Nm']}")

print(f"\n[当前引擎 · 带 GBM]  (全部 97 trials)")
a = run(True)
print(f"  trials={a['n_trials']} frames={a['n_frames']:,}")
print(f"  GBM   : ols_slope={a['slope']:.4f}  intercept={a['intercept']:.2f}  "
      f"pooled_RMSE={a['rmse']:.3f}  trial_RMSE={a['rmse']:.3f}  r={a['r']:.4f}")

print(f"\n[当前引擎 · 无 GBM（基线）]  (全部 97 trials)")
b = run(False)
print(f"  trials={b['n_trials']} frames={b['n_frames']:,}")
print(f"  base  : ols_slope={b['slope']:.4f}  intercept={b['intercept']:.2f}  "
      f"trial_RMSE={b['rmse']:.3f}  r={b['r']:.4f}")

print("\n" + "="*84)
print("结论判读")
print("="*84)
print(f"  带GBM slope {a['slope']:.4f}  vs JSON {jf['ols_slope']:.4f}  -> {'一致' if abs(a['slope']-jf['ols_slope'])<0.005 else '不一致'}")
print(f"  无GBM slope {b['slope']:.4f}  vs 图中 0.0610         -> {'一致（即图为未校正模型）' if abs(b['slope']-0.061)<0.005 else '不一致'}")
