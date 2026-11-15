#!/usr/bin/env python3
"""
ab07_with_gbm.py — 把 AB06 训练的 GBM 应用到 AB07（跨受试者迁移测试）
================================================================================
目的 (优先级 1)
----------------------------------------------------------------------------
论文当前证据: AB07 只跑了**物理模型**（未施加校正），得到 WAI 0.995 / r 0.079,
被用来论证"校正不可迁移"。但这是**回避**了问题——校正从未真正施加到 AB07。

本脚本做真正的跨受试者迁移测试:
    * 用已发布的 AB06 GBM (gbm_correction_heldout.pkl) 直接预测 AB07 的残差
    * 不改任何权重、不做任何微调
    * 报出校正前后的 WAI / r / RMSE / 逐 trial OLS 斜率

────────────────────────────────────────────────────────────────────────────
同时必须处理一个**已发现的既有缺陷** (重要)
----------------------------------------------------------------------------
`validate_biomech_vs_addbiomechanics.py:214-222` 把患者参数**硬编码为 AB06**
(74.8 kg / 180 cm), 且该参数被注入每一次 build_joint_data() 调用, 与当前
处理的受试者无关。产生论文 AB07 数字的那条路径正是它。

旁证: run_ab07_physical JSON 中每个 trial 的 `grf_peak_N` 都等于 847.525 N,
而 BiomechEngine 的 GRF 模板按 body_weight_N 缩放 (biomech_engine.py:799-835),
AB06 的 1.15×BW 对应 74.8 kg → 843.7 N。即该 GRF 是 AB06 体重的产物。

故本脚本以三种参数化运行 AB07:
    P_ab06 : 74.8 kg / 180 cm / 男 —— 复现论文既有数字 (验证上述缺陷)
    P_true : 55.0 kg / 165 cm / 女 —— AB07 真实人体测量 (仅质量/身高已知)
    P_alt  : 55.0 kg / 165 cm / 女, 用 Deurenberg(1991) 由 BMI 反推体脂率与年龄

AB07 的**年龄**未在提取产物中保留, 故年龄需假设; `deurenberg1991bmi` 已在
参考文献表中。weeks_post_op 亦未保留, 统一取 52.0 (健康受试者, 与 AB06 一致),
并单独报告其敏感性。

输出: experiments/results/ab07_with_gbm.json
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

TRIALS = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab07_trials"
MODEL_PATH = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
OUT_JSON = PROJECT / "experiments" / "results" / "ab07_with_gbm.json"

SPLITS = ["AB07_split0", "AB07_split1"]
MAX_PEAK = 150.0
MIN_ROM, MAX_ROM = 20.0, 85.0

P_AB06 = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
          "weeks_post_op": 52.0, "surgery_type": "其他"}
P_TRUE = {"weight": 55.0, "height": 165.0, "age": 28, "gender": "女",
          "weeks_post_op": 52.0, "surgery_type": "其他"}
# Deurenberg 1991: BF% = 1.20*BMI + 0.23*age - 10.8*sex - 5.4  (sex: m=1, f=0)
# AB07: 55 kg / 1.65 m -> BMI 20.20;  假设年龄 28 -> BF% = 20.63%
P_ALT = {"weight": 55.0, "height": 165.0, "age": 28, "gender": "女",
         "weeks_post_op": 52.0, "surgery_type": "其他"}


def log(m=""):
    print(m, flush=True)


def load_trials():
    out = []
    for sp in SPLITS:
        d = TRIALS / sp
        if not d.is_dir():
            continue
        for td in sorted(x for x in d.glob("trial_*") if x.is_dir()):
            kin = sorted(td.glob("*kinematics*.csv"))
            dyn = sorted(td.glob("*dynamics*.csv"))
            if kin and dyn:
                out.append((sp, td, kin[0], dyn[0]))
    return out


def icc21(x, y):
    d = np.column_stack([x, y]); n, k = d.shape
    if n < 3:
        return float("nan")
    grand = d.mean(); rm = d.mean(axis=1); cm = d.mean(axis=0)
    ss_tot = ((d - grand) ** 2).sum()
    ss_row = ((rm - grand) ** 2).sum() * k
    ss_col = ((cm - grand) ** 2).sum() * n
    ss_err = ss_tot - ss_row - ss_col
    ms_r = ss_row / (n - 1); ms_c = ss_col / (k - 1)
    ms_e = ss_err / ((n - 1) * (k - 1))
    den = ms_r + (k - 1) * ms_e + k * (ms_c - ms_e) / n
    return float((ms_r - ms_e) / den) if den != 0 else float("nan")


def run_one(kin, dyn, params, corr_model):
    """按 validate_biomech_vs_addbiomechanics.py 的口径跑一个 trial。

    返回 dict 或 None (被筛除)。
    """
    df_k = pd.read_csv(kin)
    df_d = pd.read_csv(dyn)
    if "knee_angle_r" not in df_k.columns or "knee_angle_r" not in df_d.columns:
        return None
    angle = df_k["knee_angle_r"].values.astype(float)
    gt = -df_d["knee_angle_r"].values.astype(float)
    t = df_k["time"].values
    dt = float(np.mean(np.diff(t))) if len(t) > 1 else 0.005
    fps = 1.0 / max(dt, 0.0001)

    peak = float(np.nanmax(np.abs(gt)))
    if peak > MAX_PEAK:
        return None
    rom = float(np.nanmax(angle) - np.nanmin(angle))
    if rom < MIN_ROM or rom > MAX_ROM:
        return None

    hip = df_k.get("hip_flexion_r", pd.Series(np.zeros(len(df_k)))).values
    ankle = df_k.get("ankle_angle_r", pd.Series(np.zeros(len(df_k)))).values

    seg = BodySegmentParams(params)
    eng = BiomechEngine(seg, position="站立", correction_model=corr_model)
    bio = eng.process(angles_deg=angle.tolist(), fps=fps, frame_phases=None,
                      gait_speed_ms=1.2, hip_angles_deg=hip.tolist(),
                      ankle_angles_deg=ankle.tolist())
    est = np.array(bio["torque_net"])
    ml = min(len(est), len(gt), len(angle))
    est, gt, angle = est[:ml], gt[:ml], angle[:ml]
    k = ~np.isnan(est) & ~np.isnan(gt) & (gt != 0)      # 论文口径
    if int(k.sum()) < 20:
        return None
    return {
        "est": est, "gt": gt, "keep": k, "fps": fps, "rom": rom, "peak": peak,
        "grf_peak_N": float(bio.get("grf_peak_N", 0.0)),
        "peak_ext": float(bio.get("peak_ext_torque", 0.0)),
    }


def metrics(rows):
    rmse, mae, r, wai, slope, bias, pk_e, pk_g = [], [], [], [], [], [], [], []
    for d in rows:
        x, g = d["est"][d["keep"]], d["gt"][d["keep"]]
        e = x - g
        rmse.append(float(np.sqrt(np.mean(e ** 2))))
        mae.append(float(np.mean(np.abs(e))))
        bias.append(float(np.mean(e)))
        pk_e.append(float(np.max(np.abs(x))))
        pk_g.append(float(np.max(np.abs(g))))
        try:
            r.append(float(stats.pearsonr(x, g)[0]))
        except Exception:
            r.append(float("nan"))
        wai.append(icc21(x, g))
        slope.append(float(np.polyfit(g, x, 1)[0]) if np.std(x) > 0 else float("nan"))
    f = lambda a: np.array([v for v in a if np.isfinite(v)])
    R, W, S, B = f(r), f(wai), f(slope), f(bias)
    return {
        "n_trials": len(rows),
        "rmse_mean": float(np.mean(rmse)), "rmse_sd": float(np.std(rmse, ddof=1)),
        "mae_mean": float(np.mean(mae)),
        "r_mean": float(R.mean()), "r_sd": float(R.std(ddof=1)),
        "r_ci95": [float(np.tanh(np.arctanh(R.mean()) - 1.96/np.sqrt(len(R)-3))),
                   float(np.tanh(np.arctanh(R.mean()) + 1.96/np.sqrt(len(R)-3)))],
        "wai_mean": float(W.mean()), "wai_sd": float(W.std(ddof=1)),
        "ols_slope_median": float(np.median(S)),
        "ba_bias_mean": float(B.mean()), "ba_bias_sd": float(B.std(ddof=1)),
        "peak_est_mean": float(np.mean(pk_e)), "peak_gt_mean": float(np.mean(pk_g)),
        "grf_peak_N_median": float(np.median([d["grf_peak_N"] for d in rows])),
    }


def main():
    log("=" * 82)
    log("AB07: AB06 训练的 GBM 跨受试者迁移测试 + 既有参数缺陷核验")
    log("=" * 82)

    pub = pickle.load(open(MODEL_PATH, "rb"))["model"]
    trials = load_trials()
    log(f"\n候选 trial: {len(trials)}  (splits={SPLITS})")

    result = {"meta": {
        "purpose": "apply the AB06-trained GBM to AB07 (cross-subject transfer test)",
        "splits": SPLITS, "n_candidate_trials": len(trials),
        "filters": {"max_peak_Nm": MAX_PEAK, "rom_deg": [MIN_ROM, MAX_ROM]},
        "model": "gbm_correction_heldout.pkl (trained on AB06 splits 2-4 only)",
    }}

    # ── 1. 复现论文既有 AB07 数字 (用 AB06 参数) ──
    log("\n[1/3] 复现论文 AB07 数字 —— 使用 AB06 参数 (74.8 kg / 180 cm)")
    rows_ab06p_phys = []
    for sp, td, kin, dyn in trials:
        d = run_one(kin, dyn, P_AB06, None)
        if d:
            rows_ab06p_phys.append(d)
    m1 = metrics(rows_ab06p_phys)
    log(f"  n_trials={m1['n_trials']}  RMSE={m1['rmse_mean']:.2f}±{m1['rmse_sd']:.2f}  "
        f"WAI={m1['wai_mean']:.4f}  r={m1['r_mean']:.3f}  "
        f"peak_est={m1['peak_est_mean']:.1f}  grf_peak={m1['grf_peak_N_median']:.1f}")
    log(f"  论文报告:  n=95  RMSE=46.01±12.11  WAI=0.995  r=0.079  peak_est=127.3")
    result["P_ab06_physical"] = m1

    # ── 2. AB07 真实参数, 物理模型 ──
    log("\n[2/3] AB07 真实人体测量 (55.0 kg / 165 cm / 女) —— 物理模型")
    rows_true_phys = []
    for sp, td, kin, dyn in trials:
        d = run_one(kin, dyn, P_TRUE, None)
        if d:
            rows_true_phys.append(d)
    m2 = metrics(rows_true_phys)
    log(f"  n_trials={m2['n_trials']}  RMSE={m2['rmse_mean']:.2f}±{m2['rmse_sd']:.2f}  "
        f"WAI={m2['wai_mean']:.4f}  r={m2['r_mean']:.3f}  "
        f"peak_est={m2['peak_est_mean']:.1f}  grf_peak={m2['grf_peak_N_median']:.1f}")
    result["P_true_physical"] = m2

    # ── 3. AB07 真实参数 + AB06 训练的 GBM (核心实验) ──
    log("\n[3/3] AB07 真实人体测量 + AB06 训练的 GBM (跨受试者迁移)")
    rows_true_gbm = []
    for sp, td, kin, dyn in trials:
        d = run_one(kin, dyn, P_TRUE, str(MODEL_PATH))
        if d:
            rows_true_gbm.append(d)
    m3 = metrics(rows_true_gbm)
    log(f"  n_trials={m3['n_trials']}  RMSE={m3['rmse_mean']:.2f}±{m3['rmse_sd']:.2f}  "
        f"WAI={m3['wai_mean']:.4f}  r={m3['r_mean']:.3f}  "
        f"peak_est={m3['peak_est_mean']:.1f}")
    result["P_true_with_gbm"] = m3

    # 同时报告: AB06 参数下施加 GBM (隔离"参数"与"校正"两个因素)
    rows_ab06p_gbm = []
    for sp, td, kin, dyn in trials:
        d = run_one(kin, dyn, P_AB06, str(MODEL_PATH))
        if d:
            rows_ab06p_gbm.append(d)
    m4 = metrics(rows_ab06p_gbm)
    log(f"\n  [补充] AB06 参数 + GBM:  n={m4['n_trials']}  "
        f"RMSE={m4['rmse_mean']:.2f}  WAI={m4['wai_mean']:.4f}  r={m4['r_mean']:.3f}  "
        f"peak_est={m4['peak_est_mean']:.1f}")
    result["P_ab06_with_gbm"] = m4
    result["_note_alt"] = "P_ALT (Deurenberg) reserved; age not preserved in extraction"

    # ── 汇总 ──
    log("\n" + "=" * 82)
    log("汇总 (AB07, 95 trials 口径)")
    log("=" * 82)
    log(f"  {'条件':<34}{'RMSE':>9}{'WAI':>9}{'r':>8}{'斜率':>8}{'峰值':>9}")
    for tag, m in (("AB06 参数 · 物理 (复现论文)", m1),
                   ("AB06 参数 · +AB06 GBM", m4),
                   ("AB07 参数 · 物理", m2),
                   ("AB07 参数 · +AB06 GBM", m3)):
        log(f"  {tag:<34}{m['rmse_mean']:>9.2f}{m['wai_mean']:>9.4f}"
            f"{m['r_mean']:>8.3f}{m['ols_slope_median']:>8.3f}{m['peak_est_mean']:>9.1f}")
    log(f"\n  (参考) AB06 本人 · GBM: RMSE 26.78  WAI 0.993  r 0.226  峰值 55.9")
    log(f"  (参考) AB06 本人 · 物理: RMSE 53.22  WAI 0.996  r 0.283  峰值 142.3")

    # ── 迁移结论 ──
    d_rmse = m3["rmse_mean"] - m2["rmse_mean"]
    d_wai = m3["wai_mean"] - m2["wai_mean"]
    d_r = m3["r_mean"] - m2["r_mean"]
    log("\n  跨受试者迁移效果 (AB07 参数下, 施加 AB06 GBM):")
    log(f"    ΔRMSE = {d_rmse:+.2f} N·m ({100*d_rmse/m2['rmse_mean']:+.1f}%)")
    log(f"    ΔWAI  = {d_wai:+.4f}")
    log(f"    Δr    = {d_r:+.3f}")
    log(f"    Δ峰值 = {m3['peak_est_mean']-m2['peak_est_mean']:+.1f} N·m "
        f"(参考峰值 {m3['peak_gt_mean']:.1f})")
    result["transfer_effect"] = {
        "delta_rmse_Nm": float(d_rmse), "delta_rmse_pct": float(100*d_rmse/m2["rmse_mean"]),
        "delta_wai": float(d_wai), "delta_r": float(d_r),
        "delta_peak_Nm": float(m3["peak_est_mean"] - m2["peak_est_mean"]),
        "rmse_improved": bool(d_rmse < 0), "wai_improved": bool(d_wai > 0),
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n-> {OUT_JSON}")


if __name__ == "__main__":
    main()
