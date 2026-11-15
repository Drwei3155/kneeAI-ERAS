#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
oracle_grf_experiment.py — 用实测 GRF 替换模板 GRF 的单因素实验（97 trial 同口径）
=================================================================================
问题：论文把幅值误差归因于"载荷输入缺失试次特异信息"，但此前无法单独检验。
方法：同一物理模型（无 GBM）、同一 97 个留出 trial，仅把 Stage-2 的模板垂直 GRF
      换成 b3d 中仪器跑台实测的垂直 GRF（oracle 条件，部署中不可得），其余路径不变。

输出：experiments/results/oracle_grf_experiment.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "experiments"))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402
from run_final_analysis import icc_2_1_within_trial  # noqa: E402

TRIALS_DIR = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
GRF_NPZ = PROJECT / "experiments" / "results" / "measured_grf_ab06.npz"
OUT_JSON = PROJECT / "experiments" / "results" / "oracle_grf_experiment.json"
EVAL_SPLITS = ["AB06_split0", "AB06_split1"]
TORQUE_PEAK_THRESH = 150.0
PATIENT = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
           "weeks_post_op": 52.0, "surgery_type": "其他"}


def trial_list():
    """与主分析完全相同的 97 trial 入选规则。"""
    out = []
    for kf in sorted(TRIALS_DIR.rglob("*_kinematics.csv")):
        if kf.parent.parent.name not in EVAL_SPLITS:
            continue
        dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
        try:
            gt = -pd.read_csv(dyn)["knee_angle_r"].values.astype(float)
        except Exception:
            continue
        gt = gt[~np.isnan(gt)]
        if len(gt) < 20 or np.max(np.abs(gt)) > TORQUE_PEAK_THRESH:
            continue
        out.append(kf)
    return out


def metrics(est, gt):
    err = est - gt
    return dict(
        rmse=float(np.sqrt(np.mean(err ** 2))),
        mae=float(np.mean(np.abs(err))),
        r=float(stats.pearsonr(est, gt)[0]),
        icc=float(icc_2_1_within_trial(est, gt)),
        bias=float(np.mean(err)),
        peak_est=float(np.max(np.abs(est))),
        peak_gt=float(np.max(np.abs(gt))),
        slope=float(np.polyfit(gt, est, 1)[0]),
        n=int(len(est)),
    )


def grf_term_rms(bio, grf_used):
    """按引擎同一公式复算 M_grf（不裁剪），返回其 RMS 与有符号均值。"""
    ang = np.asarray(bio["angle_smooth"], float)
    om = np.asarray(bio["omega_deg"], float)
    a_norm = np.clip(ang / 15.0, 0.0, 1.0)
    v_dir = np.where(om >= 0, 1.0, -1.0)
    sign = a_norm + (1.0 - a_norm) * v_dir
    arm = bio["shank_length_used"] * np.sin(np.radians(ang))
    m = np.asarray(grf_used, float) * arm * 0.5 * sign
    return float(np.sqrt(np.mean(m ** 2))), float(np.mean(m))


def run_condition(kin_files, grf_store=None):
    seg = BodySegmentParams(PATIENT)
    engine = BiomechEngine(seg, position="站立", correction_model=None)
    rows, pooled_e, pooled_g = [], [], []
    for kf in kin_files:
        split, idx = kf.parent.parent.name, int(kf.parent.name.split("_")[1])
        df_k = pd.read_csv(kf)
        dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
        df_d = pd.read_csv(dyn)
        fps = 1.0 / max(float(np.mean(np.diff(df_k["time"]))), 1e-4)
        ang = df_k["knee_angle_r"].values.astype(float)
        gt = -df_d["knee_angle_r"].values.astype(float)
        hip = df_k.get("hip_flexion_r", pd.Series(np.zeros(len(df_k)))).values
        ankle = df_k.get("ankle_angle_r", pd.Series(np.zeros(len(df_k)))).values

        if grf_store is not None:
            key = f"{split}_t{idx}"
            if key not in grf_store:
                continue
            g = np.asarray(grf_store[key], float)
            if len(g) != len(ang):
                continue
            engine.grf_estimator.estimate_vertical_grf_v2 = lambda *a, __g=g, **k: __g
        else:
            from core.biomech_engine import GRFEstimator
            engine.grf_estimator.estimate_vertical_grf_v2 = (
                GRFEstimator.estimate_vertical_grf_v2.__get__(engine.grf_estimator))

        bio = engine.process(angles_deg=ang.tolist(), fps=fps, frame_phases=None,
                             gait_speed_ms=1.2, hip_angles_deg=hip.tolist(),
                             ankle_angles_deg=ankle.tolist())
        est = np.array(bio.get("torque_net", []), float)
        m = min(len(est), len(gt))
        est, g2 = est[:m], gt[:m]
        mask = ~np.isnan(est) & ~np.isnan(g2) & (g2 != 0)
        est, g2 = est[mask], g2[mask]
        if len(est) < 20:
            continue
        met = metrics(est, g2)
        grf_used = np.array(bio.get("grf_vertical", []), float)
        mrms, mmean = grf_term_rms(bio, grf_used)
        met.update(split=split, trial=idx,
                   grf_peak_N=float(np.max(grf_used)),
                   grf_mean_N=float(np.mean(grf_used)),
                   Mgrf_rms=float(mrms), Mgrf_signed_mean=float(mmean))
        rows.append(met)
        pooled_e.extend(est.tolist())
        pooled_g.extend(g2.tolist())

    pm = metrics(np.array(pooled_e), np.array(pooled_g))
    return rows, pm


def summarize(rows, label):
    keys = ["rmse", "mae", "r", "icc", "bias", "peak_est", "peak_gt", "slope",
            "grf_peak_N", "grf_mean_N", "Mgrf_rms", "Mgrf_signed_mean"]
    out = {"label": label, "n_trials": len(rows)}
    for k in keys:
        v = np.array([r[k] for r in rows], float)
        out[k] = {"mean": float(np.nanmean(v)), "sd": float(np.nanstd(v, ddof=1))}
    return out


def main():
    t0 = time.time()
    grf_store = dict(np.load(GRF_NPZ))
    kin = trial_list()
    print(f"[data] eligible trials: {len(kin)} (measured GRF available: {len(grf_store)})")

    print("[1/2] template GRF (baseline) ...")
    rows_t, pooled_t = run_condition(kin, None)
    print(f"  trials={len(rows_t)}")
    print("[2/2] measured GRF (oracle) ...")
    rows_o, pooled_o = run_condition(kin, grf_store)
    print(f"  trials={len(rows_o)}")

    st, so = summarize(rows_t, "template_physical"), summarize(rows_o, "oracle_physical")
    peak_err_t = (st["peak_est"]["mean"] / st["peak_gt"]["mean"] - 1) * 100
    peak_err_o = (so["peak_est"]["mean"] / so["peak_gt"]["mean"] - 1) * 100

    result = {
        "description": "Single-factor substitution of the template vertical GRF with the "
                       "instrumented-treadmill measurement; physical model only (no GBM); "
                       "identical 97 held-out AB06 walking trials in both conditions.",
        "n_trials": {"template": len(rows_t), "oracle": len(rows_o)},
        "trial_level": {"template": st, "oracle": so},
        "pooled_frame_level": {"template": pooled_t, "oracle": pooled_o},
        "peak_moment_error_pct": {"template": peak_err_t, "oracle": peak_err_o},
        "reproduction_check_template_vs_paper": {
            "trial_rmse_mean": [st["rmse"]["mean"], 53.221],
            "peak_est_mean_Nm": [st["peak_est"]["mean"], 142.3],
            "peak_gt_mean_Nm": [st["peak_gt"]["mean"], 75.9],
            "pearson_r_mean": [st["r"]["mean"], 0.2833],
        },
        "elapsed_s": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n" + "=" * 84)
    print("TRIAL-LEVEL (mean ± SD over 97 trials)")
    print("=" * 84)
    print(f"{'metric':<18}{'template':>24}{'oracle GRF':>24}")
    print("-" * 66)
    for k in ["rmse", "mae", "r", "icc", "bias", "peak_est", "peak_gt", "slope",
              "grf_peak_N", "grf_mean_N", "Mgrf_rms", "Mgrf_signed_mean"]:
        print(f"{k:<18}{st[k]['mean']:>11.3f} ± {st[k]['sd']:<10.3f}"
              f"{so[k]['mean']:>11.3f} ± {so[k]['sd']:<10.3f}")
    print("\nPOOLED: rmse template=%.3f oracle=%.3f | r %.3f / %.3f | bias %.2f / %.2f"
          % (pooled_t["rmse"], pooled_o["rmse"], pooled_t["r"], pooled_o["r"],
             pooled_t["bias"], pooled_o["bias"]))
    print("PEAK ERROR: template %+.1f%%   oracle %+.1f%%" % (peak_err_t, peak_err_o))
    print(f"\n[saved] {OUT_JSON} ({result['elapsed_s']}s)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
