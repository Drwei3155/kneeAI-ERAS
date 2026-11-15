# -*- coding: utf-8 -*-
"""ab06_age_sensitivity.py — AB06 age 28 vs 20（header 占位值）对 Tier2 指标的影响"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate_all_subjects as E  # noqa: E402

OUT = HERE / "audit_2026-11-14" / "ab06_age_sensitivity.json"
SPLITS = ["split0", "split1"]


def run(age):
    res = E.evaluate_subject("AB06", E.DEFAULT_MODEL, "subject", SPLITS,
                             age=age, gender="男", log=lambda *a: None)
    m = res["metrics"]
    pt = res["per_trial"]
    return {
        "age": age,
        "pooled_rmse_phys": m["pooled_rmse_phys"],
        "pooled_rmse_gbm": m["pooled_rmse_gbm"],
        "trial_rmse_gbm": sum(r["rmse_gbm"] for r in pt) / len(pt),
        "icc21_gbm": m["icc21_mean_gbm"],
        "pooled_r_gbm": m.get("pooled_r_gbm"),
    }


rows = [run(28), run(20)]
json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for r in rows:
    print(r)
print("wrote", OUT)
