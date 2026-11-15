# -*- coding: utf-8 -*-
"""verify_decomposition_mask.py — 在论文的 49,002 帧口径上重算力矩分解（模板 vs 实测）"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "experiments"))
from core.biomech_engine import (BiomechEngine, BodySegmentParams, GRAVITY,  # noqa: E402
                                 GRFEstimator)

TRIALS = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
GRF_NPZ = PROJECT / "experiments" / "results" / "measured_grf_ab06.npz"
OUT = PROJECT / "experiments" / "results" / "moment_decomposition_49002.json"
EVAL = ["AB06_split0", "AB06_split1"]
PATIENT = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
           "weeks_post_op": 52.0, "surgery_type": "其他"}


def terms(bio, seg, grf):
    ang = np.asarray(bio["angle_smooth"], float)
    om = np.asarray(bio["omega_deg"], float)
    al = np.radians(np.asarray(bio["alpha_deg"], float))
    ts = np.radians(90.0 - ang)
    tt = np.radians(ang * 0.6)
    a = np.clip(ang / 15.0, 0.0, 1.0)
    v = np.where(om >= 0, 1.0, -1.0)
    sign = a + (1.0 - a) * v
    return (seg.I_shank * al + seg.I_thigh * al * 0.168,
            seg.m_shank * GRAVITY * seg.L_com_shank * np.cos(ts)
            + seg.m_thigh * GRAVITY * seg.L_com_thigh * np.cos(tt) * 0.30,
            np.asarray(grf, float) * seg.L_shank * np.sin(np.radians(ang)) * 0.5 * sign)


def run(grf_store=None):
    seg = BodySegmentParams(PATIENT)
    eng = BiomechEngine(seg, position="站立", correction_model=None)
    acc = {k: [] for k in ["gt", "grf", "grav", "iner"]}
    for kf in sorted(TRIALS.rglob("*_kinematics.csv")):
        if kf.parent.parent.name not in EVAL:
            continue
        dyn = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
        gt = -pd.read_csv(dyn)["knee_angle_r"].values.astype(float)
        if len(gt) < 20 or np.max(np.abs(gt[~np.isnan(gt)])) > 150:
            continue
        df = pd.read_csv(kf)
        fps = 1.0 / max(float(np.mean(np.diff(df["time"]))), 1e-4)
        if grf_store is not None:
            key = f"{kf.parent.parent.name}_t{int(kf.parent.name.split('_')[1])}"
            g = np.asarray(grf_store[key], float)
            if len(g) != len(gt):
                continue
            eng.grf_estimator.estimate_vertical_grf_v2 = lambda *a, __g=g, **k: __g
        else:
            eng.grf_estimator.estimate_vertical_grf_v2 = (
                GRFEstimator.estimate_vertical_grf_v2.__get__(eng.grf_estimator))
        bio = eng.process(angles_deg=df["knee_angle_r"].values.astype(float).tolist(),
                          fps=fps, frame_phases=None, gait_speed_ms=1.2,
                          hip_angles_deg=df["hip_flexion_r"].values.tolist(),
                          ankle_angles_deg=df["ankle_angle_r"].values.tolist())
        est = np.asarray(bio["torque_net"], float)
        m = min(len(est), len(gt))
        e, g = est[:m], gt[:m]
        mask = ~np.isnan(e) & ~np.isnan(g) & (g != 0)
        if mask.sum() < 20:
            continue
        i, gr, gf = terms(bio, seg, bio["grf_vertical"])
        acc["gt"].append(g[mask]); acc["grf"].append(gf[:m][mask])
        acc["grav"].append(gr[:m][mask]); acc["iner"].append(i[:m][mask])
    return {k: np.concatenate(v) for k, v in acc.items()}


def stats(x):
    return {"n": int(len(x)), "mean": float(x.mean()),
            "rms": float(np.sqrt(np.mean(x ** 2))), "sd": float(x.std(ddof=1))}


store = dict(np.load(GRF_NPZ))
res = {"mask": "97 trials, reference frames != 0, 49,002 frames",
       "template": {}, "oracle": {}}
for name, gs in [("template", None), ("oracle", store)]:
    d = run(gs)
    res[name] = {k: stats(v) for k, v in d.items()}
    print(name, {k: (round(s["mean"], 2), round(s["rms"], 2)) for k, s in res[name].items()})

OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
print("saved", OUT)
