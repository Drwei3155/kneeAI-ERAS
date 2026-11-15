#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_final_analysis.py — 最终论文数字综合重算 (2026-07-31)
=========================================================
在严格 held-out 的 97 个平地步行 trial（AB06 split0+split1, peak knee moment < 150 N·m）
上，使用 gbm_correction_heldout.pkl 重跑 BiomechEngine，一次性输出：

  (1) Tier 3 权威数字  — 复合/Quad/Ham 肌力指数、H/Q、步行利用率（mean±SD, range）
  (2) Bland-Altman 双口径 — pooled 逐帧 bias/LoA  +  逐 trial bias（含 JSON 口径的 |bias| 均值）
  (3) 跨 trial 相关     — trial-mean 力矩、trial-peak 力矩的估计 vs 参考 的 r / ICC(2,1) / BA
  (4) 帧级汇总          — RMSE/MAE/ICC/r（复现 run_final_heldout 数值，作 sanity check）

另生成 fig7_cross_trial.png（跨 trial 散点图）。

用法（在项目根目录）:
    .venv\\Scripts\\python.exe experiments\\run_final_analysis.py
输出:
    experiments/results/final_analysis.json
    experiments/figures/fig7_cross_trial.png
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams, estimate_muscle_strength

# ══════════════════════════════════════════════════════════════
#  配置（与 validate_biomech_vs_addbiomechanics.py 严格一致）
# ══════════════════════════════════════════════════════════════
TRIALS_DIR = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
EVAL_SPLITS = ["AB06_split0", "AB06_split1"]
MODEL_PATH = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
TORQUE_PEAK_THRESH = 150.0  # N·m
OUT_JSON = PROJECT / "experiments" / "results" / "final_analysis.json"
OUT_FIG = PROJECT / "experiments" / "figures" / "fig7_cross_trial.png"

# 与 run_final_heldout 完全相同的受试者参数
PATIENT = {
    "weight": 74.8, "height": 180.0, "age": 28,
    "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他",
}


def icc_2_1_pingouin(df_wide: pd.DataFrame) -> float:
    """标准 ICC(2,1)：two-way random, single measures, absolute agreement。
    实现 pingouin 的公式 (Koo & Li 2016)。
    df_wide: rows = subjects (trials), cols = measurements (est, ref)。
    """
    df = df_wide.dropna()
    n = df.shape[0]          # subjects
    k = df.shape[1]          # raters/measurements
    if n < 3 or k < 2:
        return float("nan")
    grand = df.to_numpy().mean()
    row_means = df.mean(axis=1).to_numpy()
    col_means = df.mean(axis=0).to_numpy()
    ss_total = ((df.to_numpy() - grand) ** 2).sum()
    ss_between_rows = ((row_means - grand) ** 2).sum() * k
    ss_between_cols = ((col_means - grand) ** 2).sum() * n
    ss_res = ss_total - ss_between_rows - ss_between_cols
    df_row = n - 1
    df_col = k - 1
    df_res = (n - 1) * (k - 1)
    if df_res <= 0:
        return float("nan")
    msr = ss_between_rows / df_row
    mse = ss_res / df_res
    msc = ss_between_cols / df_col
    icc = (msr - mse) / (msr + (k - 1) * mse + (k / n) * (msc - mse))
    return float(np.clip(icc, -1, 1))


def per_trial_waveform_icc(est: np.ndarray, gt: np.ndarray) -> float:
    """[已弃用] 逐 trial 方差比指标 —— **不是 ICC(2,1)**。

    ⚠️ 本函数输出的值在论文中曾被称为 "within-trial waveform agreement index
    (WAI)"。它不含 subjects 均方 (MSR) 且把误差项除以 n, 因此**不是** Koo & Li
    (2016) 的 ICC(2,1)。受控扰动实验 (experiments/audit_wai_behavior.py) 显示
    它对时间反转、相位随机化等破坏时间同步性的扰动几乎不敏感 (时间反转后仍报
    0.9887), 故不能作为波形一致性指标使用。

    论文现报告标准 ICC(2,1) (见下方 icc_2_1_within_trial)。本函数仅为向后兼容
    保留, 其输出写入 "wai_variance_ratio" 字段, 请勿引用为 ICC。
    """
    x, y = est, gt
    n = len(x)
    if n < 3:
        return 0.0
    s2_x = np.var(x, ddof=1); s2_y = np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2_x + s2_y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2_x + s2_y - 2 * cov) / n
    if msb + msw == 0:
        return 0.0
    return float(np.clip((msb - msw) / (msb + msw), -1, 1))


def icc_2_1_within_trial(est: np.ndarray, gt: np.ndarray) -> float:
    """标准 ICC(2,1) 绝对一致性, 单次测量 (Koo & Li 2016) —— 论文所报指标。

    把每个 trial 的帧视为 subjects, 估计与参考视为两次测量。
    """
    x = np.asarray(est, dtype=float); y = np.asarray(gt, dtype=float)
    m = ~np.isnan(x) & ~np.isnan(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 3:
        return float("nan")
    d = np.column_stack([x, y]); k = 2
    grand = d.mean(); rm = d.mean(axis=1); cm = d.mean(axis=0)
    ss_tot = ((d - grand) ** 2).sum()
    ss_row = ((rm - grand) ** 2).sum() * k
    ss_col = ((cm - grand) ** 2).sum() * n
    ss_err = ss_tot - ss_row - ss_col
    msr = ss_row / (n - 1); msc = ss_col / (k - 1)
    mse = ss_err / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / den) if den != 0 else float("nan")


def process_one_trial(kin_file: Path, engine: BiomechEngine,
                      return_arrays: bool = False):
    """处理单个 trial，返回 dict；return_arrays=True 时附加对齐后的 est/gt 数组。"""
    dyn_file = kin_file.parent / kin_file.name.replace("_kinematics.csv", "_dynamics.csv")
    if not dyn_file.exists():
        return None
    df_k = pd.read_csv(kin_file)
    df_d = pd.read_csv(dyn_file)
    if "knee_angle_r" not in df_k.columns:
        return None
    dt = float(np.mean(np.diff(df_k["time"]))) if len(df_k) > 1 else 0.005
    fps = 1.0 / max(dt, 0.0001)
    angle = df_k["knee_angle_r"].values.astype(float)
    gt_raw = df_d["knee_angle_r"].values.astype(float)
    gt = -gt_raw  # OpenSim flexor-positive -> 临床 extensor-positive

    valid = ~np.isnan(gt)
    if np.sum(valid) < 20:
        return None
    peak_gt = float(np.max(np.abs(gt[valid])))
    if peak_gt > TORQUE_PEAK_THRESH:
        return None

    hip = df_k.get("hip_flexion_r", pd.Series(np.zeros(len(df_k)))).values
    ankle = df_k.get("ankle_angle_r", pd.Series(np.zeros(len(df_k)))).values

    try:
        bio = engine.process(
            angles_deg=angle.tolist(), fps=fps, frame_phases=None,
            gait_speed_ms=1.2,
            hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist(),
        )
    except Exception:
        return None

    est = np.array(bio.get("torque_net", []))
    min_len = min(len(est), len(gt), len(angle))
    est, gt, angle = est[:min_len], gt[:min_len], angle[:min_len]
    # 与 validate 脚本 compute_metrics 一致：排除 GT==0（动力学 CSV 首帧为 0）
    mask = ~np.isnan(est) & ~np.isnan(gt) & (gt != 0)
    est, gt = est[mask], gt[mask]
    if len(est) < 20:
        return None

    err = est - gt
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mae = float(np.mean(np.abs(err)))
    r_p, p_val = stats.pearsonr(est, gt)
    icc_wave = per_trial_waveform_icc(est, gt)      # 已弃用方差比, 不用于论文
    icc21 = icc_2_1_within_trial(est, gt)           # 论文所报标准 ICC(2,1)
    r2 = float(1 - np.sum(err ** 2) / np.sum((gt - gt.mean()) ** 2)) if np.var(gt) > 0 else 0.0
    trial_bias = float(np.mean(err))
    trial_sd = float(np.std(err, ddof=1)) if len(err) > 1 else 0.0

    muscle = estimate_muscle_strength(bio, engine.seg)
    hq = (bio.get("peak_flex_torque", 0) / bio.get("peak_ext_torque", 1)
          if bio.get("peak_ext_torque", 0) > 0 else float("nan"))

    res = {
        "trial": f"{kin_file.parent.parent.name}/{kin_file.parent.name}",
        "n_frames": int(len(est)),
        "fps": float(fps),
        "rmse_Nm": rmse,
        "mae_Nm": mae,
        "pearson_r": float(r_p),
        "pearson_p": float(p_val),
        "r_squared": r2,
        "icc_waveform": icc_wave,          # 兼容旧字段 (方差比, 已弃用)
        "icc21_within_trial": icc21,       # 论文所报指标
        "ba_trial_bias_Nm": trial_bias,
        "ba_trial_sd_Nm": trial_sd,
        "peak_est_Nm": float(np.max(np.abs(est))),
        "peak_gt_Nm": float(np.max(np.abs(gt))),
        "mean_est_Nm": float(np.mean(est)),
        "mean_gt_Nm": float(np.mean(gt)),
        "mean_ext_est_Nm": float(np.mean(est[est > 0])) if np.any(est > 0) else 0.0,
        "mean_ext_gt_Nm": float(np.mean(gt[gt > 0])) if np.any(gt > 0) else 0.0,
        "muscle_quad": float(muscle["quad"]),
        "muscle_ham": float(muscle["ham"]),
        "muscle_composite": float(muscle["composite"]),
        "muscle_torq_max_used": float(muscle.get("torq_max_used", engine.seg.torq_max_quad)),
        "hq_ratio": hq,
        "bio_peak_ext": float(bio.get("peak_ext_torque", 0)),
        "bio_peak_flex": float(bio.get("peak_flex_torque", 0)),
        "grf_peak_N": float(bio.get("grf_peak_N", 0)),
        "grf_method": bio.get("grf_method", ""),
        "grf_peak_BW": float(bio.get("grf_peak_BW_ratio", 0)),
    }
    if return_arrays:
        res["_est"] = est
        res["_gt"] = gt
    return res


def main():
    print("=" * 70)
    print("FINAL ANALYSIS — held-out 97 trials, gbm_correction_heldout.pkl")
    print("=" * 70)

    seg = BodySegmentParams(PATIENT)
    engine_gbm = BiomechEngine(seg, position="站立", correction_model=str(MODEL_PATH))
    engine_phys = BiomechEngine(seg, position="站立", correction_model=None)  # 无 GBM 基线

    all_kin = sorted(TRIALS_DIR.rglob("*_kinematics.csv"))
    kin_files = [kf for kf in all_kin if kf.parent.parent.name in EVAL_SPLITS]
    print(f"[数据] 找到 {len(kin_files)} 个 split0+1 kinematics 文件")

    # 单次遍历：既存汇总，也聚合 pooled 帧级数组；同时算无 GBM 基线
    per_trial = []
    skipped = []
    all_est = []
    all_gt = []
    baseline_rmse = []
    baseline_r = []
    baseline_peak_est = []
    baseline_peak_gt = []
    baseline_icc = []
    for kf in kin_files:
        res = process_one_trial(kf, engine_gbm, return_arrays=True)
        if res is None:
            dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
            try:
                df_d = pd.read_csv(dyn)
                pk = float(np.max(np.abs(-df_d["knee_angle_r"].values)))
                skipped.append(f"{kf.parent.parent.name}/{kf.parent.name}: peak_gt={pk:.1f}")
            except Exception:
                skipped.append(f"{kf.parent.parent.name}/{kf.parent.name}: read fail")
            continue
        all_est.extend(res.pop("_est").tolist())
        all_gt.extend(res.pop("_gt").tolist())
        per_trial.append(res)

        # 无 GBM 基线（同一 trial，纯物理引擎）
        dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
        df_k = pd.read_csv(kf); df_d = pd.read_csv(dyn)
        dt = float(np.mean(np.diff(df_k["time"]))) if len(df_k) > 1 else 0.005
        fps = 1.0 / max(dt, 0.0001)
        angle = df_k["knee_angle_r"].values.astype(float)
        gt = -df_d["knee_angle_r"].values.astype(float)
        hip = df_k.get("hip_flexion_r", pd.Series(np.zeros(len(df_k)))).values
        ankle = df_k.get("ankle_angle_r", pd.Series(np.zeros(len(df_k)))).values
        try:
            bio_p = engine_phys.process(angles_deg=angle.tolist(), fps=fps,
                                        frame_phases=None, gait_speed_ms=1.2,
                                        hip_angles_deg=hip.tolist(),
                                        ankle_angles_deg=ankle.tolist())
        except Exception:
            continue
        est_p = np.array(bio_p.get("torque_net", []))
        m = min(len(est_p), len(gt))
        est_p, gt_p = est_p[:m], gt[:m]
        mk = ~np.isnan(est_p) & ~np.isnan(gt_p) & (gt_p != 0)
        est_p, gt_p = est_p[mk], gt_p[mk]
        if len(est_p) < 20:
            continue
        baseline_rmse.append(float(np.sqrt(np.mean((est_p - gt_p) ** 2))))
        baseline_peak_est.append(float(np.max(np.abs(est_p))))
        baseline_peak_gt.append(float(np.max(np.abs(gt_p))))
        baseline_icc.append(per_trial_waveform_icc(est_p, gt_p))
        try:
            baseline_r.append(float(stats.pearsonr(est_p, gt_p)[0]))
        except Exception:
            baseline_r.append(float("nan"))

    n = len(per_trial)
    total_frames = int(sum(t["n_frames"] for t in per_trial))
    print(f"[数据] 有效 trial: {n}  跳过: {len(skipped)}")
    for s in skipped:
        print(f"   ✗ {s}")

    # ── pooled 逐帧指标 ──
    all_est = np.array(all_est); all_gt = np.array(all_gt)
    pool_err = all_est - all_gt
    pooled_bias = float(np.mean(pool_err))
    pooled_sd = float(np.std(pool_err, ddof=1))
    pooled_loa_lo = pooled_bias - 1.96 * pooled_sd
    pooled_loa_hi = pooled_bias + 1.96 * pooled_sd
    pooled_rmse = float(np.sqrt(np.mean(pool_err ** 2)))
    pooled_r, _ = stats.pearsonr(all_est, all_gt)
    ols_slope, ols_inter, *_ = stats.linregress(all_gt, all_est)
    print(f"\n[Pooled 逐帧] n_frames={len(all_est):,}")
    print(f"  RMSE={pooled_rmse:.3f} N·m, r={pooled_r:.4f}")
    print(f"  OLS: y = {ols_slope:.3f}x + {ols_inter:.1f}")
    print(f"  bias={pooled_bias:.3f} N·m, SD={pooled_sd:.3f}, LoA=[{pooled_loa_lo:.3f}, {pooled_loa_hi:.3f}]")

    # ── 逐 trial 指标汇总 ──
    arr = np.array([t["rmse_Nm"] for t in per_trial])
    arr_mae = np.array([t["mae_Nm"] for t in per_trial])
    arr_r = np.array([t["pearson_r"] for t in per_trial])
    arr_icc = np.array([t["icc_waveform"] for t in per_trial])
    arr_icc21 = np.array([t["icc21_within_trial"] for t in per_trial
                          if not np.isnan(t["icc21_within_trial"])])
    arr_bias = np.array([t["ba_trial_bias_Nm"] for t in per_trial])
    arr_abs_bias = np.abs(arr_bias)
    arr_peak_est = np.array([t["peak_est_Nm"] for t in per_trial])
    arr_peak_gt = np.array([t["peak_gt_Nm"] for t in per_trial])

    print(f"\n[逐 trial 汇总] n={n}, total_frames={total_frames:,}")
    print(f"  RMSE = {arr.mean():.3f} ± {arr.std(ddof=1):.3f} N·m")
    print(f"  MAE  = {arr_mae.mean():.3f} ± {arr_mae.std(ddof=1):.3f} N·m")
    print(f"  r    = {arr_r.mean():.4f} ± {arr_r.std(ddof=1):.4f}")
    print(f"  ICC(2,1) within-trial = {arr_icc21.mean():.4f} ± {arr_icc21.std(ddof=1):.4f}")
    print(f"  [已弃用] variance-ratio index = {arr_icc.mean():.4f} ± {arr_icc.std(ddof=1):.4f}  (不是 ICC, 勿引用)")
    print(f"  BA bias (mean of per-trial bias) = {arr_bias.mean():.3f} ± {arr_bias.std(ddof=1):.3f} N·m")
    print(f"  BA |bias| (JSON口径) = {arr_abs_bias.mean():.3f} ± {arr_abs_bias.std(ddof=1):.3f} N·m")
    print(f"  Peak est = {arr_peak_est.mean():.1f} N·m, Peak GT = {arr_peak_gt.mean():.1f} N·m")

    # ── 无 GBM 基线（同一 97 trials，纯物理引擎）──
    if baseline_rmse:
        b_rmse = np.array(baseline_rmse)
        b_r = np.array([v for v in baseline_r if not np.isnan(v)])
        b_pe = np.array(baseline_peak_est)
        b_pg = np.array(baseline_peak_gt)
        print(f"\n[无 GBM 基线] n={len(b_rmse)}")
        print(f"  RMSE = {b_rmse.mean():.3f} ± {b_rmse.std(ddof=1):.3f} N·m")
        print(f"  r    = {b_r.mean():.4f} ± {b_r.std(ddof=1):.4f}")
        print(f"  WAI   = {np.mean(baseline_icc):.4f} ± {np.std(baseline_icc, ddof=1):.4f}")
        print(f"  Peak est = {b_pe.mean():.1f} N·m, Peak GT = {b_pg.mean():.1f} N·m")
        improve = (b_rmse.mean() - arr.mean()) / b_rmse.mean() * 100
        print(f"  GBM 改善 = {improve:.1f}%  (基线 {b_rmse.mean():.2f} → GBM {arr.mean():.2f} N·m)")

    # ── Tier 3 权威数字 ──
    comp = np.array([t["muscle_composite"] for t in per_trial])
    quad = np.array([t["muscle_quad"] for t in per_trial])
    ham = np.array([t["muscle_ham"] for t in per_trial])
    hq = np.array([t["hq_ratio"] for t in per_trial if not np.isnan(t["hq_ratio"])])

    print(f"\n[Tier 3] (n={n} trials, held-out, GBM-corrected)")
    print(f"  Composite = {comp.mean():.1f} ± {comp.std(ddof=1):.1f}  (range {comp.min():.1f}–{comp.max():.1f})")
    print(f"  Quad      = {quad.mean():.1f} ± {quad.std(ddof=1):.1f}  (range {quad.min():.1f}–{quad.max():.1f})")
    print(f"  Ham       = {ham.mean():.1f} ± {ham.std(ddof=1):.1f}  (range {ham.min():.1f}–{ham.max():.1f})")
    print(f"  H/Q       = {hq.mean():.3f} ± {hq.std(ddof=1):.3f}  (n={len(hq)})")

    # 步行利用率: 各 trial 的 peak_ext 与"估算最大等速力矩"(ACSA 模型, AB06=239.4 N·m,
    # 即 Tier 3 报告的 3.20 N·m/kg 对应的最大力矩) 之比, 保证与论文 Tier 3 内部一致。
    # 注意: estimate_muscle_strength 内部使用的 tmax_quad(AB06=248.7 N·m) 是肌力评分
    # 上限, 与 Tier 3 报告的最大等速力矩 239.4 不同源, 故此处显式使用 239.4。
    tq = 239.4  # AB06 估算最大等速力矩 (N·m), 来自 tier3_normative_validation.json
    util = np.array([t["bio_peak_ext"] / tq * 100 if tq > 0 else np.nan for t in per_trial])
    print(f"  Walking utilisation of max = {np.nanmean(util):.1f} ± {np.nanstd(util, ddof=1):.1f} %  (tmax={tq:.1f} N·m)")

    # ── 跨 trial 相关（新结果）──
    mean_est = np.array([t["mean_est_Nm"] for t in per_trial])
    mean_gt = np.array([t["mean_gt_Nm"] for t in per_trial])
    ext_est = np.array([t["mean_ext_est_Nm"] for t in per_trial])
    ext_gt = np.array([t["mean_ext_gt_Nm"] for t in per_trial])
    pk_est = np.array([t["peak_est_Nm"] for t in per_trial])
    pk_gt = np.array([t["peak_gt_Nm"] for t in per_trial])

    def trial_level_stats(x, y, label):
        r, p = stats.pearsonr(x, y)
        icc = icc_2_1_pingouin(pd.DataFrame({"est": x, "ref": y}))
        d = x - y
        bias = float(np.mean(d)); sd = float(np.std(d, ddof=1))
        loa_lo = bias - 1.96 * sd; loa_hi = bias + 1.96 * sd
        rho, _ = stats.spearmanr(x, y)
        print(f"  [{label}]  Pearson r={r:.3f} (p={p:.2e}), Spearman rho={rho:.3f}, "
              f"ICC(2,1)={icc:.3f}, bias={bias:.2f} N·m, LoA=[{loa_lo:.2f}, {loa_hi:.2f}]")
        return {"label": label, "pearson_r": round(float(r), 4), "pearson_p": float(p),
                "spearman_rho": round(float(rho), 4), "icc_2_1": round(float(icc), 4),
                "ba_bias_Nm": round(bias, 3), "ba_loa_lower": round(loa_lo, 3),
                "ba_loa_upper": round(loa_hi, 3), "n_trials": int(n)}

    cross_trial = {
        "trial_mean": trial_level_stats(mean_est, mean_gt, "Trial-mean moment (all frames)"),
        "trial_mean_ext": trial_level_stats(ext_est, ext_gt, "Trial-mean extensor moment"),
        "trial_peak": trial_level_stats(pk_est, pk_gt, "Trial-peak moment (|max|)"),
    }

    # ── 图 7: 跨 trial 散点 ──
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(1, 3, figsize=(12, 3.6))
        panels = [
            ("Trial-Mean Moment (all frames)", mean_est, mean_gt, cross_trial["trial_mean"]),
            ("Trial-Mean Extensor Moment", ext_est, ext_gt, cross_trial["trial_mean_ext"]),
            ("Trial-Peak Moment (|max|)", pk_est, pk_gt, cross_trial["trial_peak"]),
        ]
        for ax, (title, xe, xg, st) in zip(axes, panels):
            ax.scatter(xg, xe, s=28, c="#3b82f6", edgecolors="white", linewidths=0.5, zorder=3)
            ax.axline((0, 0), slope=1, color="k", ls="--", lw=0.8, alpha=0.6, zorder=2)
            slope, inter, *_ = stats.linregress(xg, xe)
            xs = np.linspace(xg.min(), xg.max(), 50)
            ax.plot(xs, slope * xs + inter, "r-", lw=1.0, zorder=4)
            ax.set_xlabel("Reference (N·m)"); ax.set_ylabel("Estimated (N·m)")
            ax.set_title(f"{title}\nr={st['pearson_r']:.3f}, ICC={st['icc_2_1']:.3f}, "
                         f"bias={st['ba_bias_Nm']:.1f}", fontsize=9)
            ax.grid(True, alpha=0.3)
        fig.tight_layout()
        OUT_FIG.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUT_FIG, dpi=300, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        print(f"\n[图] 已保存: {OUT_FIG}")
    except Exception as e:
        print(f"\n[图] 生成失败: {e}")

    # ── 汇总输出 JSON ──
    output = {
        "description": "Final analysis on held-out walking trials (AB06 split0+1, peak<150 N·m), "
                       "gbm_correction_heldout.pkl",
        "date": "2026-07-31",
        "n_trials": n,
        "total_frames": total_frames,
        "n_skipped": len(skipped),
        "skipped_reasons": skipped,
        "pooled_frame_level": {
            "n_frames": int(len(all_est)),
            "rmse_Nm": round(pooled_rmse, 3),
            "pearson_r": round(float(pooled_r), 4),
            "ols_slope": round(float(ols_slope), 4),
            "ols_intercept": round(float(ols_inter), 2),
            "bias_Nm": round(pooled_bias, 3),
            "sd_Nm": round(pooled_sd, 3),
            "loa_lower": round(pooled_loa_lo, 3),
            "loa_upper": round(pooled_loa_hi, 3),
        },
        "trial_level": {
            "n_trials": n,
            "rmse_mean_Nm": round(float(arr.mean()), 3), "rmse_std_Nm": round(float(arr.std(ddof=1)), 3),
            "mae_mean_Nm": round(float(arr_mae.mean()), 3), "mae_std_Nm": round(float(arr_mae.std(ddof=1)), 3),
            "pearson_r_mean": round(float(arr_r.mean()), 4), "pearson_r_std": round(float(arr_r.std(ddof=1)), 4),
            "icc_waveform_mean": round(float(arr_icc.mean()), 4), "icc_waveform_std": round(float(arr_icc.std(ddof=1)), 4),
        "icc21_within_trial_mean": round(float(arr_icc21.mean()), 4),
        "icc21_within_trial_std": round(float(arr_icc21.std(ddof=1)), 4),
            "ba_bias_mean_Nm": round(float(arr_bias.mean()), 3), "ba_bias_std_Nm": round(float(arr_bias.std(ddof=1)), 3),
            "ba_abs_bias_mean_Nm": round(float(arr_abs_bias.mean()), 3), "ba_abs_bias_std_Nm": round(float(arr_abs_bias.std(ddof=1)), 3),
            "peak_est_mean_Nm": round(float(arr_peak_est.mean()), 1),
            "peak_gt_mean_Nm": round(float(arr_peak_gt.mean()), 1),
            "peak_est_std_Nm": round(float(arr_peak_est.std(ddof=1)), 1),
            "peak_gt_std_Nm": round(float(arr_peak_gt.std(ddof=1)), 1),
        },
        "tier3": {
            "composite_mean": round(float(comp.mean()), 1), "composite_std": round(float(comp.std(ddof=1)), 1),
            "composite_min": round(float(comp.min()), 1), "composite_max": round(float(comp.max()), 1),
            "quad_mean": round(float(quad.mean()), 1), "quad_std": round(float(quad.std(ddof=1)), 1),
            "quad_min": round(float(quad.min()), 1), "quad_max": round(float(quad.max()), 1),
            "ham_mean": round(float(ham.mean()), 1), "ham_std": round(float(ham.std(ddof=1)), 1),
            "ham_min": round(float(ham.min()), 1), "ham_max": round(float(ham.max()), 1),
            "hq_mean": round(float(hq.mean()), 3), "hq_std": round(float(hq.std(ddof=1)), 3),
            "hq_n": int(len(hq)),
            "walking_utilisation_pct_mean": round(float(np.nanmean(util)), 1),
            "walking_utilisation_pct_std": round(float(np.nanstd(util, ddof=1)), 1),
            "torq_max_quad_Nm": round(float(tq), 1),
        },
        "cross_trial": cross_trial,
        "per_trial": per_trial,
    }
    if baseline_rmse:
        b_rmse = np.array(baseline_rmse)
        b_r = np.array([v for v in baseline_r if not np.isnan(v)])
        b_pe = np.array(baseline_peak_est)
        b_pg = np.array(baseline_peak_gt)
        output["baseline_no_gbm"] = {
            "n_trials": int(len(b_rmse)),
            "rmse_mean_Nm": round(float(b_rmse.mean()), 3),
            "rmse_std_Nm": round(float(b_rmse.std(ddof=1)), 3),
            "pearson_r_mean": round(float(b_r.mean()), 4),
            "pearson_r_std": round(float(b_r.std(ddof=1)), 4),
            "peak_est_mean_Nm": round(float(b_pe.mean()), 1),
            "peak_gt_mean_Nm": round(float(b_pg.mean()), 1),
            "icc_waveform_mean": round(float(np.mean(baseline_icc)), 4),
            "icc_waveform_std": round(float(np.std(baseline_icc, ddof=1)), 4),
            "gbm_improvement_pct": round(float((b_rmse.mean() - arr.mean()) / b_rmse.mean() * 100), 1),
        }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n[保存] → {OUT_JSON}")
    print("\n✅ 完成")


if __name__ == "__main__":
    main()
