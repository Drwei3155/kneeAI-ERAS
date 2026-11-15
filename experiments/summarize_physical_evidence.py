"""汇总论文的"物理贡献"证据链 —— 说明哪些是已知、哪些是缺失的。"""
import json, os, pickle
import numpy as np

P = r"E:\muscle\ke9.0\kneeAI-ERAS"
R = os.path.join(P, "experiments", "results")
FINAL = json.load(open(os.path.join(R, "final_analysis.json"), encoding="utf-8"))
MDL = pickle.load(open(os.path.join(P, "core", "models", "gbm_correction_heldout.pkl"), "rb"))

tl, bg, fl = FINAL["trial_level"], FINAL["baseline_no_gbm"], FINAL["pooled_frame_level"]

print("=" * 100)
print("论文已有的证据")
print("=" * 100)
rows = [
    ("物理模型 alone（无 GBM，held-out）",  bg["rmse_mean_Nm"], bg["pearson_r_mean"], bg["peak_est_mean_Nm"]),
    ("物理 + GBM（held-out，论文主结果）",  tl["rmse_mean_Nm"], tl["pearson_r_mean"], tl["peak_est_mean_Nm"]),
    ("GBM 训练域内（train）",              MDL["training_rmse"],   MDL["training_r"],   None),
    ("GBM 训练域内（val 10%）",            MDL["validation_rmse"], MDL["validation_r"], None),
]
print(f"  {'条件':38s} {'RMSE (N·m)':>11s} {'r':>8s} {'peak_est':>10s}")
for name, rmse, r, pk in rows:
    print(f"  {name:38s} {rmse:11.2f} {r:8.4f} {('—' if pk is None else f'{pk:10.1f}')}")

print()
print("=" * 100)
print("关键对比：泛化缺口")
print("=" * 100)
print(f"  GBM 在训练域内: r = {MDL['training_r']:.4f}, RMSE = {MDL['training_rmse']:.2f} N·m")
print(f"  GBM 在 held-out: r = {tl['pearson_r_mean']:.4f}, RMSE = {tl['rmse_mean_Nm']:.2f} N·m")
print(f"  -> r 从 {MDL['training_r']:.3f} 塌到 {tl['pearson_r_mean']:.3f}（差 {MDL['training_r']/tl['pearson_r_mean']:.1f} 倍）")
print(f"  -> RMSE 从 {MDL['training_rmse']:.2f} 升到 {tl['rmse_mean_Nm']:.2f} N·m（差 {tl['rmse_mean_Nm']/MDL['training_rmse']:.2f} 倍）")
print()
print("  含义：GBM 在自己的训练域内几乎完美（r=0.93），跨步行批次即崩塌。")
print("        这说明它学的是**该受试者该批次的特异性残差**，而非可迁移的物理校正。")
print("        这是论文**最强**的一项证据（直接回答'物理还是记忆'），但论文**完全未报告**。")

print()
print("=" * 100)
print("缺失的证据（无法从现有仓库获得，需重跑）")
print("=" * 100)
missing = [
    ("无 GRF 校正的完整管线", "接 口 不 支 持：use_grf_correction=False 会使 grf_vertical=None，"
                              "process() 在第 1401 行崩溃（len(None)）。故无法做该消融。"),
    ("纯 ML 对照（屏蔽物理特征 M_net 与 GRF）", "需重训：15 个特征中 2 个为物理量，须置零后重新训练 GBM 并评估。"),
    ("特征重要性排序",                          "需从模型取 permutation importance 或 SHAP（pickle 中未存）。"),
]
for a, b in missing:
    print(f"  ✗ {a}")
    print(f"      {b}")
