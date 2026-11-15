#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
summarize_per_subject.py — 把逐受试者评估 JSON 汇总成 CSV / Markdown 表
================================================================================
输入（均由 evaluate_all_subjects.py 生成）：
    experiments/results/per_subject_evaluation.json            主口径（受试者自身人体测量）
    experiments/results/per_subject_evaluation_ab06params.json 敏感性：全部用 AB06 参数
    experiments/results/per_subject_evaluation_female.json     敏感性：性别假设=女
输出：
    experiments/results/per_subject_evaluation_summary.csv
    experiments/results/per_subject_evaluation_summary.md
    experiments/results/replication_checks.json                已发表数字的复核记录

只读输入，不修改任何原始文件。
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
RES = PROJECT / "experiments" / "results"

RUNS = [
    ("subject_params", RES / "per_subject_evaluation.json", "自身 mass/height，男/28"),
    ("ab06_params", RES / "per_subject_evaluation_ab06params.json", "全部 AB06 参数"),
    ("female_assumption", RES / "per_subject_evaluation_female.json", "自身 mass/height，女/28"),
]

FIELDS = [
    ("n_trials", "trials"),
    ("n_frames", "frames"),
    ("pooled_rmse_phys", "a_pooledRMSE_phys"),
    ("pooled_rmse_gbm", "a_pooledRMSE_gbm"),
    ("trial_rmse_mean_phys", "trialRMSE_phys_mean"),
    ("trial_rmse_sd_phys", "trialRMSE_phys_sd"),
    ("trial_rmse_mean_gbm", "trialRMSE_gbm_mean"),
    ("trial_rmse_sd_gbm", "trialRMSE_gbm_sd"),
    ("icc21_mean_phys", "b_ICC21_phys_mean"),
    ("icc21_sd_phys", "b_ICC21_phys_sd"),
    ("icc21_mean_gbm", "b_ICC21_gbm_mean"),
    ("icc21_sd_gbm", "b_ICC21_gbm_sd"),
    ("pooled_r_phys", "c_pooledr_phys"),
    ("pooled_r_gbm", "c_pooledr_gbm"),
    ("trial_r_mean_phys", "c_trialr_phys_mean"),
    ("trial_r_mean_gbm", "c_trialr_gbm_mean"),
    ("affine_a", "d_affine_a"),
    ("affine_b", "d_affine_b"),
    ("pooled_rmse_affine", "d_affine_RMSE"),
    ("d1_affine_vs_gbm_rmse_pct", "d_D1_accuracy_diff_pct"),
    ("d1_trial_median_pct", "d_D1_trial_median_pct"),
    ("d2_output_distance_rmse_Nm", "d_D2_output_dist_Nm"),
    ("d2_output_distance_pct_of_gbm_rmse", "d_D2_output_dist_pct"),
    ("const_rmse", "e_const_RMSE"),
    ("ols_slope_median_phys", "aux_slope_phys"),
    ("ols_slope_median_gbm", "aux_slope_gbm"),
    ("peak_est_mean_phys_Nm", "aux_peak_phys"),
    ("peak_est_mean_gbm_Nm", "aux_peak_gbm"),
    ("peak_ref_mean_Nm", "aux_peak_ref"),
    ("corr_clip_low_Nm", "aux_clip_low"),
    ("corr_saturation_low_pct", "aux_saturation_pct"),
]


def main() -> int:
    rows = []
    loaded = {}
    for run_id, path, note in RUNS:
        if not path.exists():
            print(f"[skip] {path.name} 不存在")
            continue
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        loaded[run_id] = d
        for sub, res in d["subjects"].items():
            row = {"run": run_id, "note": note, "subject": sub,
                   "params_mode": res.get("params_mode", ""),
                   "weight_kg": res["patient"]["weight"],
                   "height_cm": res["patient"]["height"],
                   "age": res["patient"]["age"],
                   "gender": res["patient"]["gender"],
                   "anthro_source": res["patient"].get("anthropometry_source", "")}
            for k, label in FIELDS:
                row[label] = res["metrics"].get(k)
            rows.append(row)
        print(f"[ok] {path.name}: {len(d['subjects'])} 受试者, status={d.get('status')}")

    csv_path = RES / "per_subject_evaluation_summary.csv"
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"-> {csv_path}")

    # ── Markdown 表（主口径）──
    main_d = loaded.get("subject_params")
    md = []
    md.append("# 逐受试者评估汇总（主口径：受试者自身 anthropometrics）\n")
    md.append("模型：`core/models/gbm_correction_heldout.pkl`（仅在 AB06 split2–4 训练，"
              "本次不重训/不微调）；过滤：peak |reference knee moment| < 150 N·m；"
              "帧掩码同 `run_final_analysis.py`（`gt != 0`）。\n")
    md.append("## 五项指标\n")
    md.append("| 受试者 | trials | frames | (a) pooled RMSE 物理 | (a) pooled RMSE GBM | "
              "(b) ICC(2,1) 物理 | (b) ICC(2,1) GBM | (c) pooled r 物理 | (c) pooled r GBM | "
              "(d) D1 精度差% | (d) D2 输出差% | (e) 常数 RMSE |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for sub, res in main_d["subjects"].items():
        m = res["metrics"]
        md.append(
            f"| {sub} | {res['n_trials']} | {res['n_frames']:,} | "
            f"{m['pooled_rmse_phys']:.2f} | {m['pooled_rmse_gbm']:.2f} | "
            f"{m['icc21_mean_phys']:.3f}±{m['icc21_sd_phys']:.3f} | "
            f"{m['icc21_mean_gbm']:.3f}±{m['icc21_sd_gbm']:.3f} | "
            f"{m['pooled_r_phys']:.3f} | {m['pooled_r_gbm']:.3f} | "
            f"{m['d1_affine_vs_gbm_rmse_pct']:+.2f} | "
            f"{m['d2_output_distance_pct_of_gbm_rmse']:.1f} | {m['const_rmse']:.2f} |")
    md.append("\n注：(d) D1 = (RMSE_affine − RMSE_GBM)/RMSE_GBM×100，负值表示两参数仿射映射的"
              "pooled RMSE 低于 GBM；(d) D2 = RMSE(仿射输出 − GBM 输出)/RMSE(GBM vs 参考)×100，"
              "度量两个估计器输出的距离。论文的 0.2% 属于 D1，但需用消融协议（训练帧拟合 + "
              "重训 GBM），见 `affine_02pct_reproduction.json`。\n")
    md.append("## 逐 trial RMSE（论文表 2 口径：均值 ± trial 间 SD）\n")
    md.append("| 受试者 | 物理 | GBM | 峰值估计 物理/GBM/参考 (N·m) | 斜率中位 物理/GBM |")
    md.append("|---|---|---|---|---|")
    for sub, res in main_d["subjects"].items():
        m = res["metrics"]
        md.append(f"| {sub} | {m['trial_rmse_mean_phys']:.2f} ± {m['trial_rmse_sd_phys']:.2f} | "
                  f"{m['trial_rmse_mean_gbm']:.2f} ± {m['trial_rmse_sd_gbm']:.2f} | "
                  f"{m['peak_est_mean_phys_Nm']:.1f}/{m['peak_est_mean_gbm_Nm']:.1f}/"
                  f"{m['peak_ref_mean_Nm']:.1f} | "
                  f"{m['ols_slope_median_phys']:.3f}/{m['ols_slope_median_gbm']:.3f} |")
    md_path = RES / "per_subject_evaluation_summary.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"-> {md_path}")

    # ── 已发表数字复核记录 ──
    checks = {"AB06_gate": main_d.get("self_check_AB06"),
              "affine_02pct": None, "AB07_replication": None}
    aff = RES / "affine_02pct_reproduction.json"
    if aff.exists():
        checks["affine_02pct"] = json.load(open(aff, encoding="utf-8"))
    ab07 = main_d["subjects"].get("AB07")
    if ab07:
        m = ab07["metrics"]
        paper = {"n_trials": 95, "n_frames": 56297,
                 "trial_rmse_phys_mean": 30.91, "trial_rmse_phys_sd": 9.09,
                 "trial_rmse_gbm_mean": 19.51, "trial_rmse_gbm_sd": 4.52,
                 "peak_est_phys_Nm": 85.6, "peak_ref_Nm": 62.8,
                 "icc21_gbm_mean": -0.046, "trial_r_gbm_mean": -0.049}
        got = {"n_trials": ab07["n_trials"], "n_frames": ab07["n_frames"],
               "trial_rmse_phys_mean": m["trial_rmse_mean_phys"],
               "trial_rmse_phys_sd": m["trial_rmse_sd_phys"],
               "trial_rmse_gbm_mean": m["trial_rmse_mean_gbm"],
               "trial_rmse_gbm_sd": m["trial_rmse_sd_gbm"],
               "peak_est_phys_Nm": m["peak_est_mean_phys_Nm"],
               "peak_ref_Nm": m["peak_ref_mean_Nm"],
               "icc21_gbm_mean": m["icc21_mean_gbm"],
               "trial_r_gbm_mean": m["trial_r_mean_gbm"]}
        items = []
        for k, exp in paper.items():
            meas = got[k]
            if abs(exp) >= 1.0:
                rel = abs(meas - exp) / abs(exp) * 100.0
                ok = rel < 1.0
            else:
                # 近零量（ICC / r）用绝对容差：论文只保留 3 位小数，±0.001 即舍入级
                rel = None
                ok = abs(meas - exp) <= 0.001
            items.append({"name": k, "paper": exp, "measured": meas,
                          "rel_err_pct": None if rel is None else round(rel, 3),
                          "abs_diff": round(abs(meas - exp), 5),
                          "pass": bool(ok)})
        checks["AB07_replication"] = {"items": items,
                                       "all_pass": all(i["pass"] for i in items),
                                       "note": "AB07 主口径（55 kg/165 cm/女，无 ROM 过滤）"}
    rc_path = RES / "replication_checks.json"
    with open(rc_path, "w", encoding="utf-8") as f:
        json.dump(checks, f, indent=2, ensure_ascii=False)
    print(f"-> {rc_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
