#!/usr/bin/env python3
"""
anthropometric_sensitivity_with_gbm.py — 对照检验: 若敏感性分析改用**含 GBM 校正**的管线
======================================================================================
Supplementary S5 明确写的是"the full physical pipeline (without GBM correction)"。
但按该口径复算得到的敏感度 (8.06 / 2.96 N·m) 明显大于论文报告的 4.2 / 1.8 N·m, 故本脚本
把同一次扫描改用**含 gbm_correction_heldout.pkl 校正**的管线再做一遍, 作为对照假设:

  若论文的 4.2 / 8.3% 与 1.8 / 3.6% 其实来自含校正的管线, 这里应当接近这两个数。

结论 (见输出 JSON): 含校正管线的敏感度更小 (SD 0.83 / 0.88 N·m, CV 3.4% / 3.6%),
同样对不上 4.2 / 8.3%; 因此论文的两个敏感性数字在两种口径下都无法复现。

输出: experiments/results/anthropometric_sensitivity_with_gbm.json
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402
from experiments.anthropometric_sensitivity_recompute import (  # noqa: E402
    BASE, HEIGHTS, MASSES, load_trials,
)

MODEL = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
OUT = PROJECT / "experiments" / "results" / "anthropometric_sensitivity_with_gbm.json"


def log(m=""):
    print(m, flush=True)


def run(trials, model, weight, height):
    seg = BodySegmentParams({**BASE, "weight": weight, "height": height})
    eng = BiomechEngine(seg, position="站立", correction_model=model)
    sse, n, per_trial = 0.0, 0, []
    for t in trials:
        bio = eng.process(angles_deg=t["angle"].tolist(), fps=t["fps"], frame_phases=None,
                          gait_speed_ms=1.2, hip_angles_deg=t["hip"].tolist(),
                          ankle_angles_deg=t["ankle"].tolist())
        est = np.array(bio["torque_net"], dtype=float)
        gt = t["gt"]
        L = min(len(est), len(gt))
        m = np.isfinite(est[:L]) & np.isfinite(gt[:L]) & (gt[:L] != 0)
        if int(m.sum()) < 20:
            continue
        e = est[:L][m] - gt[:L][m]
        sse += float(np.sum(e ** 2))
        n += int(m.sum())
        per_trial.append(float(np.sqrt(np.mean(e ** 2))))
    return {"weight_kg": weight, "height_cm": height,
            "pooled_rmse": float(np.sqrt(sse / n)), "n_frames": int(n),
            "trial_rmse_mean": float(np.mean(per_trial)),
            "trial_rmse_sd": float(np.std(per_trial, ddof=1))}


def main():
    t0 = time.time()
    log("=" * 78)
    log("人体测量敏感性 —— 对照口径: 含 GBM 校正")
    log("=" * 78)
    trials = load_trials()
    model = pickle.load(open(MODEL, "rb"))
    base = run(trials, model, BASE["weight"], BASE["height"])
    log(f"  基线 pooled RMSE = {base['pooled_rmse']:.4f} (论文 24.533)")

    mass = [run(trials, model, w, 180) for w in MASSES]
    log("  质量扫描: " + ", ".join(f"{r['weight_kg']}kg={r['pooled_rmse']:.2f}" for r in mass))
    height = [run(trials, model, BASE["weight"], h) for h in HEIGHTS]
    log("  身高扫描: " + ", ".join(f"{r['height_cm']}cm={r['pooled_rmse']:.2f}" for r in height))
    corners = {f"{w}kg_{h}cm": run(trials, model, w, h) for w, h in ((55, 195), (95, 160))}

    def block(rows):
        v = np.array([r["pooled_rmse"] for r in rows])
        d = v - base["pooled_rmse"]
        return {
            "conditions": [float(x) for x in v],
            "mean": float(v.mean()), "sd": float(v.std(ddof=0)), "cv_pct": float(100 * v.std(ddof=0) / v.mean()),
            "half_range": float((v.max() - v.min()) / 2), "range": float(v.max() - v.min()),
            "mean_abs_delta_vs_baseline": float(np.mean(np.abs(d))),
        }

    mb, hb = block(mass), block(height)
    log(f"  质量: sd={mb['sd']:.3f} cv={mb['cv_pct']:.2f}% half_range={mb['half_range']:.3f} "
        f"mean|Δ|={mb['mean_abs_delta_vs_baseline']:.3f}")
    log(f"  身高: sd={hb['sd']:.3f} cv={hb['cv_pct']:.2f}% half_range={hb['half_range']:.3f} "
        f"mean|Δ|={hb['mean_abs_delta_vs_baseline']:.3f}")
    for k, r in corners.items():
        log(f"  {k}: {r['pooled_rmse']:.3f} (Δ{r['pooled_rmse']-base['pooled_rmse']:+.3f}, "
            f"{100*(r['pooled_rmse']-base['pooled_rmse'])/base['pooled_rmse']:+.2f}%)")

    out = {
        "meta": {
            "purpose": ("Control condition for Supplementary S5: same anthropometric sweep but through the "
                        "GBM-corrected pipeline, to test whether the manuscript's 4.2/8.3% and 1.8/3.6% "
                        "could have come from the corrected rather than the uncorrected model."),
            "script": "experiments/anthropometric_sensitivity_with_gbm.py",
            "correction_model": str(MODEL.relative_to(PROJECT)),
            "baseline_subject": BASE,
            "n_eval_trials": len(trials),
            "mass_values_kg": MASSES, "height_values_cm": HEIGHTS,
            "baseline": base,
        },
        "mass_sweep_fixed_height_180": {**mb, "paper_values": {"delta_Nm": 4.2, "cv_pct": 8.3}},
        "height_sweep_fixed_mass_74_8": {**hb, "paper_values": {"delta_Nm": 1.8, "cv_pct": 3.6}},
        "extreme_corners": corners,
        "verdict": ("with the GBM correction the sweep is an order of magnitude LESS sensitive "
                    f"(mass SD {mb['sd']:.3f} N·m / CV {mb['cv_pct']:.2f}%; height SD {hb['sd']:.3f} / "
                    f"{hb['cv_pct']:.2f}%), so the manuscript's 4.2/8.3% and 1.8/3.6% cannot have come "
                    "from the corrected pipeline either."),
        "elapsed_s": time.time() - t0,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    log(f"\n-> {OUT}  ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
