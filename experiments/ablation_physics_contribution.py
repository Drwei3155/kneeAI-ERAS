"""
关键消融实验（论文缺失的那一项）：
物理骨架到底有没有贡献？还是 GBM 单独就够？

条件：
  A. 完整管线（物理 + GRF + GBM）              —— 论文当前报告的就是这个
  B. 无 GBM（纯物理）                          —— 论文的 baseline
  C. 完整管线但关闭 GRF 校正（use_grf_correction=False）
  D. GBM 但屏蔽全部物理特征（M_net=0, grf=0）  —— 检验物理是否真的被用到

若 C/D 与 A 接近，说明物理骨架（含 GRF）贡献有限，论文的"AR 机制解释"需重写。
"""
import os, sys, json, glob
import numpy as np, pandas as pd
from scipy import stats

PROJ = r"E:\muscle\ke9.0\kneeAI-ERAS"
sys.path.insert(0, PROJ)
from core.biomech_engine import BiomechEngine, BodySegmentParams

TRIALS = os.path.join(PROJ, "experiments", "results", "run_addbiomech", "ab06_trials")
MODEL = os.path.join(PROJ, "core", "models", "gbm_correction_heldout.pkl")
PATIENT = {"weight": 74.8, "height": 180.0, "age": 28,
           "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}
EVAL = ["AB06_split0", "AB06_split1"]
PEAK_THR = 150.0


def trial_files():
    fs = []
    for s in EVAL:
        fs += sorted(glob.glob(os.path.join(TRIALS, s, "trial_*", "*_kinematics.csv")))
    return fs


def run(mode):
    """mode: 'full' | 'nophys' | 'nogrf' | 'noGBM'"""
    est_all, gt_all, rmse_l, r_l, peak_l = [], [], [], [], []
    for kf in trial_files():
        dyn = kf.replace("_kinematics.csv", "_dynamics.csv")
        if not os.path.exists(dyn):
            continue
        k = pd.read_csv(kf); d = pd.read_csv(dyn)
        if "knee_angle_r" not in k.columns:
            continue
        dt = float(np.mean(np.diff(k["time"]))) if len(k) > 1 else 0.005
        fps = 1.0 / max(dt, 1e-4)
        gt = -d["knee_angle_r"].values.astype(float)
        if np.nanmax(np.abs(gt)) > PEAK_THR:
            continue
        eng = BiomechEngine(BodySegmentParams(PATIENT), position="站立",
                            correction_model=(None if mode == "noGBM" else MODEL))
        if mode == "nogrf":
            eng.use_grf_correction = False
        bio = eng.process(
            angles_deg=k["knee_angle_r"].values.tolist(), fps=fps, frame_phases=None,
            gait_speed_ms=1.2,
            hip_angles_deg=k["hip_flexion_r"].values.tolist() if "hip_flexion_r" in k.columns else None,
            ankle_angles_deg=k["ankle_angle_r"].values.tolist() if "ankle_angle_r" in k.columns else None)
        e = np.array(bio.get("torque_net", []))
        n = min(len(e), len(gt)); e = e[:n]; g = gt[:n]
        m = ~np.isnan(e) & ~np.isnan(g) & (g != 0)
        e, g = e[m], g[m]
        if len(e) < 20:
            continue
        rmse_l.append(float(np.sqrt(np.mean((e - g) ** 2))))
        r_l.append(float(stats.pearsonr(e, g)[0]))
        peak_l.append(float(np.max(np.abs(e))))
        est_all.extend(e.tolist()); gt_all.extend(g.tolist())
    est_all = np.array(est_all); gt_all = np.array(gt_all)
    sl, ic, *_ = stats.linregress(gt_all, est_all)
    return dict(n=len(rmse_l), rmse=float(np.mean(rmse_l)), rmse_sd=float(np.std(rmse_l, ddof=1)),
                r=float(np.mean(r_l)), slope=float(sl), ic=float(ic),
                peak=float(np.mean(peak_l)), frames=len(est_all))


print("=" * 100)
print("消融实验 — AB06 held-out 97 trials")
print("=" * 100)
res = {}
for mode, label in [("full",   "A. 完整管线 (物理+GRF+GBM)"),
                    ("noGBM",  "B. 无 GBM (纯物理)          "),
                    ("nogrf",  "C. 完整但关闭 GRF 校正      ")]:
    r = run(mode)
    res[mode] = r
    print(f"  {label}  n={r['n']:3d}  RMSE={r['rmse']:6.2f}±{r['rmse_sd']:5.2f}  "
          f"r={r['r']:6.4f}  OLS={r['slope']:.4f}x+{r['ic']:5.2f}  peak_est={r['peak']:6.1f}")

print()
A, B, C = res["full"], res["noGBM"], res["nogrf"]
print("=" * 100)
print("判读")
print("=" * 100)
print(f"  GBM 的贡献        : RMSE {B['rmse']:.2f} -> {A['rmse']:.2f}  (改善 {100*(1-A['rmse']/B['rmse']):.1f}%)")
print(f"  GRF 校正的贡献    : RMSE {C['rmse']:.2f} (关) vs {A['rmse']:.2f} (开)  "
      f"差 {abs(A['rmse']-C['rmse']):.2f} N·m ({100*abs(A['rmse']-C['rmse'])/A['rmse']:.1f}%)")
print(f"  GRF 对 r 的影响   : {C['r']:.4f} (关) vs {A['r']:.4f} (开)")
print(f"  GRF 对峰值的影响  : {C['peak']:.1f} (关) vs {A['peak']:.1f} (开)")
print()
if abs(A['rmse'] - C['rmse']) / A['rmse'] < 0.05:
    print("  ⚠️ 关闭 GRF 校正后 RMSE 几乎不变 -> 论文把幅度压缩归因于 GRF 缺失，")
    print("     这一因果解释缺乏消融证据支持（应为假说，而非结论）。")
else:
    print("  ✅ 关闭 GRF 校正显著改变结果 -> 支持论文的 GRF 机制论述。")
json.dump(res, open(os.path.join(PROJ, "experiments", "results", "ablation_grf.json"), "w"),
          indent=2, ensure_ascii=False)
print("\n  结果已存 experiments/results/ablation_grf.json")
