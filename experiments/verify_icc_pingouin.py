#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_icc_pingouin.py — 自检：验证 final_analysis.json 的 cross_trial ICC(2,1)
====================================================================
独立用标准 Shrout-Fleiss / Koo-Li ICC(2,1) 公式（纯 numpy）重算三个
cross-trial 分析的 ICC，与 final_analysis.json 里 run_final_analysis.py
输出的值对比。若一致，说明 ICC 计算正确。

用法（项目根目录）:
    .venv\\Scripts\\python.exe experiments\\verify_icc_pingouin.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
JSON = PROJECT / "experiments" / "results" / "final_analysis.json"


def icc21_standard(df_wide: pd.DataFrame) -> float:
    """标准 ICC(2,1) = (MSR-MSE) / (MSR + (k-1)MSE + (k/n)(MSC-MSE))。
    two-way random effects, single measurement, absolute agreement (Koo & Li 2016)。"""
    df = df_wide.dropna()
    n = df.shape[0]          # subjects (trials)
    k = df.shape[1]          # raters/measurements (est, ref)
    grand = df.to_numpy().mean()
    row_means = df.mean(axis=1).to_numpy()
    col_means = df.mean(axis=0).to_numpy()
    ss_total = ((df.to_numpy() - grand) ** 2).sum()
    ss_between_rows = ((row_means - grand) ** 2).sum() * k
    ss_between_cols = ((col_means - grand) ** 2).sum() * n
    ss_res = ss_total - ss_between_rows - ss_between_cols
    df_row = n - 1
    df_col = k - 1
    df_res = (n - 1) * (k - 1)
    msr = ss_between_rows / df_row
    msc = ss_between_cols / df_col
    mse = ss_res / df_res
    icc = (msr - mse) / (msr + (k - 1) * mse + (k / n) * (msc - mse))
    return float(np.clip(icc, -1, 1))


def main():
    with open(JSON, encoding="utf-8") as f:
        data = json.load(f)
    per_trial = data["per_trial"]

    print("=" * 64)
    print("ICC(2,1) 自检：JSON 输出 vs 标准公式独立重算")
    print("=" * 64)

    analyses = [
        ("trial_mean（全部帧均值）", "mean_est_Nm", "mean_gt_Nm", "trial_mean"),
        ("trial_mean_ext（伸肌相均值）", "mean_ext_est_Nm", "mean_ext_gt_Nm", "trial_mean_ext"),
        ("trial_peak（峰值）", "peak_est_Nm", "peak_gt_Nm", "trial_peak"),
    ]

    ok = True
    for label, xk, yk, key in analyses:
        x = np.array([t[xk] for t in per_trial])
        y = np.array([t[yk] for t in per_trial])
        std = icc21_standard(pd.DataFrame({"est": x, "ref": y}))
        json_val = data["cross_trial"][key]["icc_2_1"]
        match = abs(std - json_val) < 0.001
        ok = ok and match
        print(f"\n【{label}】  n={len(x)}")
        print(f"  JSON 现值  : {json_val:+.4f}")
        print(f"  标准公式   : {std:+.4f}")
        print(f"  一致       : {'✅' if match else '❌ 不一致！'}")

    print("\n" + "=" * 64)
    print("结论: " + ("✅ 全部一致，ICC(2,1) 计算正确" if ok else "❌ 存在不一致，需排查"))
    print("=" * 64)


if __name__ == "__main__":
    main()
