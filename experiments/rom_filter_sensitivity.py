#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quantify the effect of the ROM 20-85 deg filter (not applied by run_final_analysis).

The published tier-2 protocol applied only `peak knee moment < 150 Nm`; the GBM
training filter also had ROM 20-85 deg. Two new-subject trials fall outside that
ROM window (AB10: 8.1 deg, AB13: 7.2 deg). This script recomputes the subject-level
pooled RMSE / trial-mean RMSE with and without those trials, exactly, using the
per-trial rows stored in per_subject_evaluation.json.

Writes: experiments/results/rom_filter_sensitivity.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
RES = PROJECT / "experiments" / "results"
EVAL = RES / "per_subject_evaluation.json"
OUT = RES / "rom_filter_sensitivity.json"

MIN_ROM, MAX_ROM = 20.0, 85.0


def main():
    d = json.load(open(EVAL, encoding="utf-8"))
    out = {"meta": {
        "purpose": ("effect of also applying the ROM 20-85 deg filter used by the GBM "
                    "training set (run_final_analysis.py applies only peak < 150 N·m)"),
        "method": ("exact recomputation from per-trial rmse and n_frames: "
                   "pooled MSE = sum(mse_t * n_t) / sum(n_t)"),
    }, "subjects": {}}

    for sub, res in d["subjects"].items():
        csv = PROJECT / "experiments" / "results" / "run_addbiomech" / f"{sub.lower()}_trials" / "all_splits_summary.csv"
        if not csv.exists():
            out["subjects"][sub] = {"note": "no all_splits_summary.csv; ROM unavailable"}
            continue
        sm = pd.read_csv(csv)
        sm = sm[sm["split"].astype(str).str.contains("split0|split1")]
        bad = sm[(sm["knee_rom_deg"] < MIN_ROM) | (sm["knee_rom_deg"] > MAX_ROM)]
        if bad.empty:
            out["subjects"][sub] = {"n_rom_excluded": 0, "identical": True}
            continue
        bad_keys = {(r.split, f"trial_{int(r.trial)}") for r in bad.itertuples()}
        rows = res["per_trial"]
        keep = [r for r in rows if (r["split"], r["trial"]) not in bad_keys]
        drop = [r for r in rows if (r["split"], r["trial"]) in bad_keys]

        def pooled(rs, key):
            n = np.array([r["n_frames"] for r in rs], float)
            mse = np.array([r[key] ** 2 for r in rs], float)
            return float(np.sqrt(np.sum(mse * n) / np.sum(n)))

        def tmean(rs, key):
            return float(np.mean([r[key] for r in rs]))

        out["subjects"][sub] = {
            "n_rom_excluded": len(drop),
            "excluded_trials": [{"split": r["split"], "trial": r["trial"],
                                 "n_frames": r["n_frames"],
                                 "rmse_phys": r["rmse_phys"], "rmse_gbm": r["rmse_gbm"]}
                                for r in drop],
            "all_trials": {
                "n_trials": len(rows),
                "pooled_rmse_phys": round(pooled(rows, "rmse_phys"), 4),
                "pooled_rmse_gbm": round(pooled(rows, "rmse_gbm"), 4),
                "trial_rmse_mean_phys": round(tmean(rows, "rmse_phys"), 4),
                "trial_rmse_mean_gbm": round(tmean(rows, "rmse_gbm"), 4),
            },
            "rom_filtered": {
                "n_trials": len(keep),
                "pooled_rmse_phys": round(pooled(keep, "rmse_phys"), 4),
                "pooled_rmse_gbm": round(pooled(keep, "rmse_gbm"), 4),
                "trial_rmse_mean_phys": round(tmean(keep, "rmse_phys"), 4),
                "trial_rmse_mean_gbm": round(tmean(keep, "rmse_gbm"), 4),
            },
        }
        a = out["subjects"][sub]["all_trials"]
        b = out["subjects"][sub]["rom_filtered"]
        out["subjects"][sub]["delta_pct_gbm"] = {
            k: round(100 * (b[k] - a[k]) / a[k], 3) for k in a if k != "n_trials"
        }

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
