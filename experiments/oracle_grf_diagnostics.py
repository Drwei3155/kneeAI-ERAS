#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
oracle_grf_diagnostics.py — 三个诊断，用于改写 Results/Discussion
=================================================================
(1) 逐 trial 配对比较：模板 vs oracle 的 RMSE（改善/恶化计数、符号检验）
(2) 力矩分量分解：M_grf / 重力 / 惯性 各自的 RMS 与有符号均值（对照 GT 的 RMS）
(3) 载荷增益检查：M_grf 的“载荷→力矩”增益在两种条件下是否线性放大

输出: experiments/results/oracle_grf_diagnostics.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "experiments"))

from core.biomech_engine import BiomechEngine, BodySegmentParams, GRAVITY  # noqa: E402
from run_final_analysis import icc_2_1_within_trial  # noqa: E402

TRIALS_DIR = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
GRF_NPZ = PROJECT / "experiments" / "results" / "measured_grf_ab06.npz"
OUT = PROJECT / "experiments" / "results" / "oracle_grf_diagnostics.json"
EVAL = ["AB06_split0", "AB06_split1"]
PATIENT = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
           "weeks_post_op": 52.0, "surgery_type": "其他"}


def trial_list():
    out = []
    for kf in sorted(TRIALS_DIR.rglob("*_kinematics.csv")):
        if kf.parent.parent.name not in EVAL:
            continue
        dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
        gt = -pd.read_csv(dyn)["knee_angle_r"].values.astype(float)
        gt = gt[~np.isnan(gt)]
        if len(gt) >= 20 and np.max(np.abs(gt)) <= 150.0:
            out.append(kf)
    return out


def terms(bio, seg, grf):
    ang = np.asarray(bio["angle_smooth"], float)
    om = np.asarray(bio["omega_deg"], float)
    al = np.radians(np.asarray(bio["alpha_deg"], float))
    ts = np.radians(90.0 - ang)
    tt = np.radians(ang * 0.6)
    a_norm = np.clip(ang / 15.0, 0.0, 1.0)
    v_dir = np.where(om >= 0, 1.0, -1.0)
    sign = a_norm + (1.0 - a_norm) * v_dir
    M_shank_i = seg.I_shank * al
    M_thigh_i = seg.I_thigh * al * 0.168
    M_shank_g = seg.m_shank * GRAVITY * seg.L_com_shank * np.cos(ts)
    M_thigh_g = seg.m_thigh * GRAVITY * seg.L_com_thigh * np.cos(tt) * 0.30
    M_grf = np.asarray(grf, float) * seg.L_shank * np.sin(np.radians(ang)) * 0.5 * sign
    return dict(inertial=M_shank_i + M_thigh_i, gravity=M_shank_g + M_thigh_g, grf=M_grf)


def summarize_term(x):
    return {"rms": float(np.sqrt(np.mean(x ** 2))), "mean": float(np.mean(x)),
            "abs_mean": float(np.mean(np.abs(x)))}


def main():
    grf_store = dict(np.load(GRF_NPZ))
    kin = trial_list()
    seg = BodySegmentParams(PATIENT)
    engine = BiomechEngine(seg, position="站立", correction_model=None)
    from core.biomech_engine import GRFEstimator

    rows = []
    term_acc = {c: {"inertial": [], "gravity": [], "grf": [], "gt": []}
                for c in ["template", "oracle"]}
    for kf in kin:
        split, idx = kf.parent.parent.name, int(kf.parent.name.split("_")[1])
        df_k = pd.read_csv(kf)
        dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
        gt = -pd.read_csv(dyn)["knee_angle_r"].values.astype(float)
        fps = 1.0 / max(float(np.mean(np.diff(df_k["time"]))), 1e-4)
        ang = df_k["knee_angle_r"].values.astype(float)
        hip = df_k["hip_flexion_r"].values
        ankle = df_k["ankle_angle_r"].values
        G = np.asarray(grf_store[f"{split}_t{idx}"], float)
        rec = {"split": split, "trial": idx}
        for cond in ["template", "oracle"]:
            if cond == "oracle":
                engine.grf_estimator.estimate_vertical_grf_v2 = lambda *a, __g=G, **k: __g
            else:
                engine.grf_estimator.estimate_vertical_grf_v2 = (
                    GRFEstimator.estimate_vertical_grf_v2.__get__(engine.grf_estimator))
            bio = engine.process(angles_deg=ang.tolist(), fps=fps, frame_phases=None,
                                 gait_speed_ms=1.2, hip_angles_deg=hip.tolist(),
                                 ankle_angles_deg=ankle.tolist())
            est = np.array(bio["torque_net"], float)
            m = min(len(est), len(gt))
            e, g = est[:m], gt[:m]
            mask = ~np.isnan(e) & ~np.isnan(g) & (g != 0)
            e, g = e[mask], g[mask]
            rec[f"rmse_{cond}"] = float(np.sqrt(np.mean((e - g) ** 2)))
            rec[f"peak_{cond}"] = float(np.max(np.abs(e)))
            rec[f"icc_{cond}"] = float(icc_2_1_within_trial(e, g))
            t = terms(bio, seg, bio["grf_vertical"])
            for k, v in t.items():
                # 与 GT 同长度/同 mask
                vv = v[:m][mask]
                term_acc[cond][k].append(summarize_term(vv))
            term_acc[cond]["gt"].append(summarize_term(g))
        rows.append(rec)

    df = pd.DataFrame(rows)
    diff = df["rmse_oracle"] - df["rmse_template"]
    better = int((diff < 0).sum())
    worse = int((diff > 0).sum())
    # 符号检验（双侧）
    p_sign = float(stats.binomtest(min(better, worse), better + worse, 0.5).pvalue) \
        if (better + worse) > 0 else float("nan")
    out = {
        "n_trials": len(df),
        "paired_rmse": {
            "template_mean": float(df["rmse_template"].mean()),
            "oracle_mean": float(df["rmse_oracle"].mean()),
            "diff_mean": float(diff.mean()),
            "diff_sd": float(diff.std(ddof=1)),
            "n_oracle_better": better,
            "n_oracle_worse": worse,
            "sign_test_p": p_sign,
            "median_pct_change": float(np.median(diff / df["rmse_template"] * 100)),
        },
        "peaks": {"template_mean": float(df["peak_template"].mean()),
                  "oracle_mean": float(df["peak_oracle"].mean())},
        "icc": {"template_mean": float(df["icc_template"].mean()),
                "oracle_mean": float(df["icc_oracle"].mean())},
        "terms": {},
    }
    for cond in ["template", "oracle"]:
        out["terms"][cond] = {k: {kk: float(np.mean([x[kk] for x in v]))
                                  for kk in ["rms", "mean", "abs_mean"]}
                              for k, v in term_acc[cond].items()}
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
