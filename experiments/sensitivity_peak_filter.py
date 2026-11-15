# -*- coding: utf-8 -*-
"""sensitivity_peak_filter.py — AB06 敏感性分析：去掉 peak<150 N·m 过滤（110 trials）

由 evaluate_all_subjects.py 的同一评估函数完成；仅把阈值升高到无穷大。
输出：results/sensitivity_peak_filter.json
用于正文 Methods 2.1 / Supplementary S3 的稳健性句。
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import evaluate_all_subjects as E  # noqa: E402

E.TORQUE_PEAK_THRESH = float("inf")   # include all candidate trials
OUT = E.RESULTS_DIR / "sensitivity_peak_filter.json"


def main():
    print("[sensitivity] evaluating AB06 split0+split1 with no peak filter ...")
    res = E.evaluate_subject(
        "AB06", E.DEFAULT_MODEL, "subject", ["split0", "split1"], log=print
    )
    out = {
        "meta": {
            "purpose": "sensitivity to the peak-moment filter (150 N.m) used in the main analysis",
            "script": "experiments/sensitivity_peak_filter.py",
            "subject": "AB06",
            "splits": ["split0", "split1"],
            "filter": "none (all 110 candidate trials)",
            "milestone": "single-source evaluation; same code path as evaluate_all_subjects.py",
        },
        "subject": res["subject"],
        "params_mode": res["params_mode"],
        "n_candidate_trials": res["n_candidate_trials"],
        "n_trials": res["n_trials"],
        "n_frames": res["n_frames"],
        "n_skipped": res["n_skipped"],
        "metrics": res["metrics"],
        "per_trial": res["per_trial"],
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    m = res["metrics"]
    print(
        "[sensitivity] pooled RMSE phys=%.2f gbm=%.2f | per-trial phys=%.2f gbm=%.2f | wrote %s"
        % (
            m["pooled_rmse_phys"], m["pooled_rmse_gbm"],
            sum(r["rmse_phys"] for r in res["per_trial"]) / len(res["per_trial"]),
            sum(r["rmse_gbm"] for r in res["per_trial"]) / len(res["per_trial"]),
            OUT,
        )
    )


if __name__ == "__main__":
    main()
