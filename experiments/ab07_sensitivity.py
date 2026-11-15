# -*- coding: utf-8 -*-
"""ab07_sensitivity.py — AB07 人口学参数敏感性（female/55.0/28 vs male/55.3/20）"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate_all_subjects as E  # noqa: E402

OUT = HERE / "audit_2026-11-14" / "ab07_demographic_sensitivity.json"
SPLITS = ["split0", "split1"]


def run(tag, mass, height, gender, age):
    E.FALLBACK_DEMOGRAPHICS["AB07"] = {
        "mass_kg": mass, "height_m": height, "gender": gender,
        "source": f"sensitivity {tag}",
    }
    # 避免 TRUE_DEMOGRAPHICS 覆盖 gender（AB07 无该条目；保险起见）
    E.TRUE_DEMOGRAPHICS.pop("AB07", None)
    res = E.evaluate_subject(
        "AB07", E.DEFAULT_MODEL, "subject", SPLITS,
        age=age, gender=gender, log=lambda *a: None,
    )
    m = res["metrics"]
    pt = res["per_trial"]
    return {
        "tag": tag, "mass_kg": mass, "height_m": height, "gender": gender, "age": age,
        "n_trials": res["n_trials"], "n_frames": res["n_frames"],
        "pooled_rmse_phys": m["pooled_rmse_phys"],
        "pooled_rmse_gbm": m["pooled_rmse_gbm"],
        "trial_rmse_phys": sum(r["rmse_phys"] for r in pt) / len(pt),
        "trial_peak_est_phys": sum(r["peak_est_phys_Nm"] for r in pt) / len(pt),
        "trial_peak_gt": sum(r["peak_gt_trial_Nm"] for r in pt) / len(pt),
        "icc21_phys": m["icc21_mean_phys"],
        "pooled_r_phys": m.get("pooled_r_phys"),
    }


def main():
    rows = [
        run("A_current_female_55.0_age28", 55.0, 1.65, "女", 28),
        run("B_header_male_55.3_age20", 55.3, 1.65, "男", 20),
        run("C_female_55.3_age20", 55.3, 1.65, "女", 20),
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    for r in rows:
        print("%-30s rmse_phys=%.2f trial=%.2f peak=%.1f (gt %.1f) icc=%.3f r=%.3f"
              % (r["tag"], r["pooled_rmse_phys"], r["trial_rmse_phys"],
                 r["trial_peak_est_phys"], r["trial_peak_gt"],
                 r["icc21_phys"], r["pooled_r_phys"] or float("nan")))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
