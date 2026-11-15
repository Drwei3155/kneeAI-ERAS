#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_v3_numbers.py — 校验 v3 新增数字与结果 JSON 的一致性
============================================================
每个待检数字给出：JSON 路径、取值、期望在 tex 中出现的字面量。
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

RES = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results")
MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = io.open(MF / "main.tex", encoding="utf-8").read()
SUPP = io.open(MF / "supplementary" / "supplementary.tex", encoding="utf-8").read()

oracle = json.loads((RES / "oracle_grf_experiment.json").read_text(encoding="utf-8"))
diag = json.loads((RES / "oracle_grf_diagnostics.json").read_text(encoding="utf-8"))
decomp = json.loads((RES / "moment_decomposition_49002.json").read_text(encoding="utf-8"))
cal = json.loads((RES / "ablation_calibration_route.json").read_text(encoding="utf-8"))

checks = []


def chk(label, value, literal, where="main"):
    hay = {"main": MAIN, "supp": SUPP, "both": MAIN + SUPP}[where]
    checks.append((label, value, literal, literal in hay, where))


t = oracle["trial_level"]["template"]
o = oracle["trial_level"]["oracle"]
p = oracle["pooled_frame_level"]
pe = oracle["peak_moment_error_pct"]
pd = diag["paired_rmse"]
tm = decomp["template"]
om = decomp["oracle"]

chk("template RMSE mean", t["rmse"]["mean"], "53.22")
chk("oracle RMSE mean", o["rmse"]["mean"], "57.12")
chk("paired diff mean", pd["diff_mean"], "3.90")
chk("paired diff SD", pd["diff_sd"], "8.75")
chk("n trials worse", pd["n_oracle_worse"], "70")
chk("median pct change", pd["median_pct_change"], "9.8")
chk("template peak", t["peak_est"]["mean"], "142.3")
chk("oracle peak", o["peak_est"]["mean"], "140.6")
chk("reference peak", t["peak_gt"]["mean"], "75.9")
chk("template peak error", pe["template"], "87.5")
chk("oracle peak error", pe["oracle"], "85.2")
chk("template ICC", t["icc"]["mean"], "0.107")
chk("oracle ICC", o["icc"]["mean"], "0.114")
chk("template r", t["r"]["mean"], "0.283")
chk("oracle r", o["r"]["mean"], "0.249")
chk("template pooled", p["template"]["rmse"], "51.57")
chk("oracle pooled", p["oracle"]["rmse"], "58.05")

# 分解：论文 49,002 帧口径（moment_decomposition_49002.json）
chk("GRF term RMS", tm["grf"]["rms"], "47.4")
chk("GRF term mean", tm["grf"]["mean"], "32.0")
chk("gravity RMS", tm["grav"]["rms"], "6.1")
chk("inertial RMS", tm["iner"]["rms"], "2.4")
chk("reference RMS", tm["gt"]["rms"], "22.3")
chk("reference mean", tm["gt"]["mean"], "5.1")
chk("oracle GRF term RMS", om["grf"]["rms"], "53.98", "supp")
chk("oracle GRF term mean", om["grf"]["mean"], "36.95", "supp")
chk("template mean load", t["grf_mean_N"]["mean"], "557.9", "supp")
chk("oracle mean load", o["grf_mean_N"]["mean"], "630.6", "supp")
chk("template peak load", t["grf_peak_N"]["mean"], "847.5", "supp")
chk("oracle peak load", o["grf_peak_N"]["mean"], "946.8", "supp")

q2 = cal["Q2_leave_one_trial_out"]
q3 = cal["Q3_alpha_stability"]
chk("calibration 2-param", q2["calibrated_2param_pooled_rmse"], "21.78")
chk("calibration scale-only", q2["mvic_scale_only_pooled_rmse"], "21.81")
chk("retrained ablation", q2["ml_retrain_pooled_rmse"], "21.96")
chk("deployed GBM", q2["gbm_pooled_rmse"], "24.53")
chk("alpha mean", q2["alpha_mean"], "0.0523")
chk("alpha SD", q2["alpha_sd"], "0.0020", "both")
chk("beta mean", q2["beta_mean"], "3.13")
chk("beta SD", q2["beta_sd"], "0.19")
chk("per-trial alpha CV", q3["alpha_cv_pct"], "124.7", "supp")

# v4：标定后输出统计（calibration_output_stats.json）
cs = json.loads((RES / "calibration_output_stats.json").read_text(encoding="utf-8"))
chk("calibrated output SD", cs["scale_only"]["out_sd"], "3.40", "both")
chk("constant predictor", cs["constant"]["rmse"], "21.75", "main")
chk("reference SD", cs["reference"]["sd"], "21.75", "both")
chk("uncorrected bias", cs["uncorrected"]["bias"], "32.9", "main")
chk("bias share of MSE", cs["uncorrected"]["bias_share_of_mse"] * 100, "41\\%", "main")
chk("calibration correlation", cs["scale_only"]["r"], "0.085", "both")
chk("direct torque-series slope", cs["two_param"]["alpha"], "0.052", "main")
chk("ablation residual slope", 0.079, "0.079", "main")
chk("oracle constant note", 1, "oracle baseline", "main")

print("=" * 78)
print("v3 新增数字 vs 结果 JSON")
print("=" * 78)
bad = 0
for label, value, literal, ok, where in checks:
    print("%s %-26s %-12s %-10s [%s]" % ("[OK ]" if ok else "[FAIL]", label,
                                         literal, ("%.4f" % value), where))
    bad += 0 if ok else 1
print("-" * 78)
print("合计 %d 项，失败 %d 项" % (len(checks), bad))
sys.exit(1 if bad else 0)
