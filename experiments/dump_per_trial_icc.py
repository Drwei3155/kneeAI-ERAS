#!/usr/bin/env python3
"""
dump_per_trial_icc.py — 为图表脚本输出逐 trial 的标准 ICC(2,1)
================================================================================
背景: `final_analysis.json` 的 per_trial 只存了 `icc_waveform`(旧 WAI 指标),
未存标准 ICC(2,1)。图表脚本需要逐 trial 的 ICC(2,1) 才能画 Figure 5 的 (B) 面板。

本脚本独立重跑 AB06 的 97 个评估 trial, 逐 trial 计算标准 ICC(2,1) 并写出,
与 `authoritative_numbers.json` 中的聚合值互为校验。

输出: experiments/results/per_trial_icc21.json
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
OUT = RESULTS / "per_trial_icc21.json"
MODEL = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
P_AB06 = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
          "weeks_post_op": 52.0, "surgery_type": "其他"}


def icc21(x, y):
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


def main():
    root = RESULTS / "run_addbiomech" / "ab06_trials"
    rows = []
    for sp in ("AB06_split0", "AB06_split1"):
        d = root / sp
        if not d.is_dir():
            continue
        for td in sorted(x for x in d.glob("trial_*") if x.is_dir()):
            kin = sorted(td.glob("*kinematics*.csv"))
            dyn = sorted(td.glob("*dynamics*.csv"))
            if not kin or not dyn:
                continue
            dk = pd.read_csv(kin[0]); dd = pd.read_csv(dyn[0])
            angle = dk["knee_angle_r"].values.astype(float)
            gt = -dd["knee_angle_r"].values.astype(float)
            dt = float(np.mean(np.diff(dk["time"]))) if len(dk) > 1 else 0.005
            fps = 1.0 / max(dt, 0.0001)
            if float(np.nanmax(np.abs(gt))) > 150.0:
                continue
            rom = float(np.nanmax(angle) - np.nanmin(angle))
            if rom < 20.0 or rom > 85.0:
                continue
            hip = dk.get("hip_flexion_r", pd.Series(np.zeros(len(dk)))).values
            ankle = dk.get("ankle_angle_r", pd.Series(np.zeros(len(dk)))).values
            seg = BodySegmentParams(P_AB06)
            eng = BiomechEngine(seg, position="站立", correction_model=str(MODEL))
            bio = eng.process(angles_deg=angle.tolist(), fps=fps, frame_phases=None,
                              gait_speed_ms=1.2, hip_angles_deg=hip.tolist(),
                              ankle_angles_deg=ankle.tolist())
            est = np.array(bio["torque_net"])
            m = min(len(est), len(gt))
            est, gt = est[:m], gt[:m]
            k = ~np.isnan(est) & ~np.isnan(gt) & (gt != 0)
            if int(k.sum()) < 20:
                continue
            rows.append({
                "trial": f"{sp}/{td.name}",
                "n_frames": int(k.sum()),
                "icc21": icc21(est[k], gt[k]),
                "pearson_r": float(stats.pearsonr(est[k], gt[k])[0]),
                "rmse": float(np.sqrt(np.mean((est[k] - gt[k]) ** 2))),
                "ba_bias": float(np.mean(est[k] - gt[k])),
                "peak_est": float(np.max(np.abs(est[k]))),
                "peak_gt": float(np.max(np.abs(gt[k]))),
            })
    ic = np.array([r["icc21"] for r in rows])
    out = {
        "_README": "Per-trial standard ICC(2,1) for AB06 held-out evaluation trials.",
        "n_trials": len(rows),
        "icc21_mean": float(ic.mean()),
        "icc21_sd": float(ic.std(ddof=1)),
        "per_trial": rows,
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  trials = {len(rows)}")
    print(f"  ICC(2,1) = {ic.mean():.4f} +/- {ic.std(ddof=1):.4f}")
    auth = json.loads((RESULTS / "authoritative_numbers.json").read_text(encoding="utf-8"))
    ref = auth["AB06_gbm"]
    print(f"  与 authoritative_numbers 对照: {ref['icc21_mean']:.4f} "
          f"(差 {abs(ic.mean()-ref['icc21_mean']):.2e})")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
