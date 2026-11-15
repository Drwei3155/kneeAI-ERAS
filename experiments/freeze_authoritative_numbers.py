#!/usr/bin/env python3
"""
freeze_authoritative_numbers.py — 冻结改稿所需的全部权威数值
================================================================================
目的
----------------------------------------------------------------------------
改稿前把所有要写入论文的数字**一次算清、写入一个只读 JSON**, 后续改稿只从
该文件取值, 避免"改了正文忘了改表"或"两处口径不一致"。

同时解决一个此前未统一的隐患: 论文中 AB06 与 AB07 的波形指标此前用了
不同的实现 (AB06 用 per_trial_waveform_icc, AB07 用 _icc_2_1, 二者同式但
与 cross-trial 的 icc_2_1_pingouin 不同)。本脚本对**两个受试者使用同一个
标准 ICC(2,1) 实现**, 使跨受试者比较在定义上可比。

指标口径 (与论文 §2.6 声称一致)
----------------------------------------------------------------------------
  ICC(2,1) : two-way random effects, single measurement, absolute agreement
             (Koo & Li 2016) —— 逐 trial 计算后取均值
  Pearson r: 逐 trial 计算后取均值
  RMSE     : 逐 trial 计算后取均值 ± SD (trial 级)
  pooled   : 全部帧合并
  帧掩码    : ~isnan(est) & ~isnan(gt) & (gt != 0)   [论文口径]

输出: experiments/results/authoritative_numbers.json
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
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

RESULTS = PROJECT / "experiments" / "results"
OUT_JSON = RESULTS / "authoritative_numbers.json"
MODEL = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"

P_AB06 = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
          "weeks_post_op": 52.0, "surgery_type": "其他"}
P_AB07 = {"weight": 55.0, "height": 165.0, "age": 28, "gender": "女",
          "weeks_post_op": 52.0, "surgery_type": "其他"}
MAX_PEAK, MIN_ROM, MAX_ROM = 150.0, 20.0, 85.0


def log(m=""):
    print(m, flush=True)


def icc21(x, y):
    """标准 ICC(2,1) 绝对一致性, 单次测量 (Koo & Li 2016)。"""
    d = np.column_stack([x, y]); n, k = d.shape
    if n < 3:
        return float("nan")
    grand = d.mean(); rm = d.mean(axis=1); cm = d.mean(axis=0)
    ss_tot = ((d - grand) ** 2).sum()
    ss_row = ((rm - grand) ** 2).sum() * k
    ss_col = ((cm - grand) ** 2).sum() * n
    ss_err = ss_tot - ss_row - ss_col
    msr = ss_row / (n - 1); msc = ss_col / (k - 1)
    mse = ss_err / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / den) if den != 0 else float("nan")


def run_subject(root, splits, params, corr_model, label):
    """逐 trial 跑引擎, 返回 per-trial 记录列表。"""
    recs = []
    for sp in splits:
        d = root / sp
        if not d.is_dir():
            continue
        for td in sorted(x for x in d.glob("trial_*") if x.is_dir()):
            kin = sorted(td.glob("*kinematics*.csv"))
            dyn = sorted(td.glob("*dynamics*.csv"))
            if not kin or not dyn:
                continue
            dk = pd.read_csv(kin[0]); dd = pd.read_csv(dyn[0])
            if "knee_angle_r" not in dk.columns or "knee_angle_r" not in dd.columns:
                continue
            angle = dk["knee_angle_r"].values.astype(float)
            gt = -dd["knee_angle_r"].values.astype(float)
            dt = float(np.mean(np.diff(dk["time"]))) if len(dk) > 1 else 0.005
            fps = 1.0 / max(dt, 0.0001)
            if float(np.nanmax(np.abs(gt))) > MAX_PEAK:
                continue
            rom = float(np.nanmax(angle) - np.nanmin(angle))
            if rom < MIN_ROM or rom > MAX_ROM:
                continue
            hip = dk.get("hip_flexion_r", pd.Series(np.zeros(len(dk)))).values
            ankle = dk.get("ankle_angle_r", pd.Series(np.zeros(len(dk)))).values
            seg = BodySegmentParams(params)
            eng = BiomechEngine(seg, position="站立", correction_model=corr_model)
            bio = eng.process(angles_deg=angle.tolist(), fps=fps, frame_phases=None,
                              gait_speed_ms=1.2, hip_angles_deg=hip.tolist(),
                              ankle_angles_deg=ankle.tolist())
            est = np.array(bio["torque_net"])
            m = min(len(est), len(gt))
            est, gt = est[:m], gt[:m]
            k = ~np.isnan(est) & ~np.isnan(gt) & (gt != 0)
            if int(k.sum()) < 20:
                continue
            recs.append({"est": est[k], "gt": gt[k]})
    log(f"    {label}: {len(recs)} trials")
    return recs


def summarise(recs):
    rmse, mae, r, icc, slope, pke, pkg, bias = ([] for _ in range(8))
    for d in recs:
        x, g = d["est"], d["gt"]
        e = x - g
        rmse.append(float(np.sqrt(np.mean(e ** 2))))
        mae.append(float(np.mean(np.abs(e))))
        bias.append(float(np.mean(e)))
        pke.append(float(np.max(np.abs(x))))
        pkg.append(float(np.max(np.abs(g))))
        try:
            r.append(float(stats.pearsonr(x, g)[0]))
        except Exception:
            pass
        icc.append(icc21(x, g))
        slope.append(float(np.polyfit(g, x, 1)[0]) if np.std(x) > 0 else np.nan)
    R = np.array(rmse); I = np.array([v for v in icc if np.isfinite(v)])
    P = np.array(r); S = np.array([v for v in slope if np.isfinite(v)])
    # pooled
    allx = np.concatenate([d["est"] for d in recs])
    allg = np.concatenate([d["gt"] for d in recs])
    pooled_bias = float(np.mean(allx - allg))
    pooled_sd = float(np.std(allx - allg, ddof=1))
    return {
        "n_trials": len(recs),
        "rmse_mean": float(R.mean()), "rmse_sd": float(R.std(ddof=1)),
        "mae_mean": float(np.mean(mae)),
        "r_mean": float(P.mean()), "r_sd": float(P.std(ddof=1)),
        "icc21_mean": float(I.mean()), "icc21_sd": float(I.std(ddof=1)),
        "ols_slope_median": float(np.median(S)),
        "peak_est_mean": float(np.mean(pke)), "peak_gt_mean": float(np.mean(pkg)),
        "peak_overest_pct": float(100 * (np.mean(pke) / np.mean(pkg) - 1)),
        "ba_bias_mean": float(np.mean(bias)), "ba_bias_sd": float(np.std(bias, ddof=1)),
        "abs_bias_mean": float(np.mean(np.abs(bias))),
        "pooled_rmse": float(np.sqrt(np.mean((allx - allg) ** 2))),
        "pooled_r": float(stats.pearsonr(allx, allg)[0]),
        "pooled_bias": pooled_bias,
        "pooled_loa": [pooled_bias - 1.96 * pooled_sd, pooled_bias + 1.96 * pooled_sd],
        "pooled_sd_of_diff": pooled_sd,
        "total_frames": int(allx.size),
    }


def main():
    log("=" * 84)
    log("冻结权威数值 —— 全部使用同一标准 ICC(2,1) 实现")
    log("=" * 84)

    A6 = RESULTS / "run_addbiomech" / "ab06_trials"
    A7 = RESULTS / "run_addbiomech" / "ab07_trials"
    out = {"_README": ("Authoritative numbers for the manuscript rewrite. Every value "
                       "here uses the standard ICC(2,1) (Koo & Li 2016) so that AB06 and "
                       "AB07 are directly comparable. Frame mask: "
                       "~isnan(est) & ~isnan(gt) & (gt != 0).")}

    log("\n[1] AB06 —— GBM-corrected (论文主结果)")
    r = run_subject(A6, ["AB06_split0", "AB06_split1"], P_AB06, str(MODEL), "AB06+GBM")
    out["AB06_gbm"] = summarise(r)

    log("\n[2] AB06 —— 物理模型 (无 GBM, 基线)")
    r = run_subject(A6, ["AB06_split0", "AB06_split1"], P_AB06, None, "AB06 physical")
    out["AB06_physical"] = summarise(r)

    log("\n[3] AB07 —— 物理模型, 正确人体测量 (修正后)")
    r = run_subject(A7, ["AB07_split0", "AB07_split1"], P_AB07, None, "AB07 physical")
    out["AB07_physical_correct_params"] = summarise(r)

    log("\n[4] AB07 —— +AB06 训练的 GBM, 正确人体测量 (跨受试者迁移)")
    r = run_subject(A7, ["AB07_split0", "AB07_split1"], P_AB07, str(MODEL), "AB07+GBM")
    out["AB07_with_gbm"] = summarise(r)

    log("\n[5] AB07 —— 物理模型, 原稿所用 AB06 参数 (仅为记录该缺陷的影响)")
    r = run_subject(A7, ["AB07_split0", "AB07_split1"], P_AB06, None, "AB07 w/ AB06 params")
    out["AB07_physical_ab06_params_DEFECTIVE"] = summarise(r)

    # ── 派生量 ──
    log("\n" + "=" * 84)
    log("汇总")
    log("=" * 84)
    log(f"  {'条件':<40}{'RMSE':>9}{'ICC(2,1)':>11}{'r':>8}{'斜率':>8}{'峰值':>8}")
    for k in ("AB06_gbm", "AB06_physical", "AB07_physical_correct_params",
              "AB07_with_gbm", "AB07_physical_ab06_params_DEFECTIVE"):
        d = out[k]
        log(f"  {k:<40}{d['rmse_mean']:>9.2f}{d['icc21_mean']:>11.4f}"
            f"{d['r_mean']:>8.3f}{d['ols_slope_median']:>8.3f}{d['peak_est_mean']:>8.1f}")

    g = out["AB06_gbm"]; b = out["AB06_physical"]
    out["derived"] = {
        "AB06_gbm_improvement_pct": float(100 * (b["rmse_mean"] - g["rmse_mean"]) / b["rmse_mean"]),
        "AB06_peak_underest_pct": float(100 * (1 - g["peak_est_mean"] / g["peak_gt_mean"])),
        "AB06_baseline_overest_pct": float(b["peak_overest_pct"]),
        "AB06_mdc95": float(1.96 * np.sqrt(2) * g["rmse_sd"]),
        "AB06_mdc95_pct_of_peak": float(100 * 1.96 * np.sqrt(2) * g["rmse_sd"] / g["peak_gt_mean"]),
        "AB07_transfer_delta_rmse": float(
            out["AB07_with_gbm"]["rmse_mean"] - out["AB07_physical_correct_params"]["rmse_mean"]),
        "AB07_transfer_delta_rmse_pct": float(100 * (
            out["AB07_with_gbm"]["rmse_mean"] - out["AB07_physical_correct_params"]["rmse_mean"]
        ) / out["AB07_physical_correct_params"]["rmse_mean"]),
        "AB07_transfer_delta_icc": float(
            out["AB07_with_gbm"]["icc21_mean"] - out["AB07_physical_correct_params"]["icc21_mean"]),
        "AB07_transfer_delta_r": float(
            out["AB07_with_gbm"]["r_mean"] - out["AB07_physical_correct_params"]["r_mean"]),
    }
    log("\n  派生量:")
    for k, v in out["derived"].items():
        log(f"    {k:<36} = {v:+.4f}")

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"\n-> {OUT_JSON}")


if __name__ == "__main__":
    main()
