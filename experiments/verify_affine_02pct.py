#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_affine_02pct.py — 复现论文"两参数线性模型匹配完整 GBM 至 0.2%"这一数字
================================================================================
背景
--------------------------------------------------------------------------------
论文（main.tex 摘要 / 4.x 消融节）称：
    a two-parameter linear model matched [the full 15-feature non-linear model]
    to within 0.2% (22.00 vs. 21.96 N·m)

这两个数字来自 experiments/ablation_linear_baseline.py：
    L1 : OLS  residual ~ M_net        （2 参数：斜率 + 截距）
    GBM: HistGradientBoostingRegressor 全 15 特征（在同一训练子集上重训）
    两者都在**留出 split0+1 的 49,002 帧**上评估，pooled RMSE 分别为
    21.996 与 21.958 → |Δ| / 21.958 = 0.172%。

⚠️ 关键口径说明（本脚本存在的原因）
--------------------------------------------------------------------------------
该 0.2% **不是**"已发布模型 (gbm_correction_heldout.pkl) 的引擎输出"与仿射映射
的对比。已发布模型经由 BiomechEngine 推理时，其校正量会被
biomech_engine.py:1427 截断在 [-torq_max_ham/2, +torq_max_quad/2]
（AB06: -93.5 N·m），因此引擎输出的 pooled RMSE = 24.533，而未截断的重建
（Mraw + model.predict(F)）只有 21.914。论文的 22.00/21.96 属于**未截断重建 +
重训 GBM** 这条管线。

本脚本用 ablation 的**同一缓存、同一划分、同一超参数**复现 22.00 / 21.96，
从而把 0.2% 的出处钉死；它不用于任何逐受试者指标，也不改动已发布模型。

输入：experiments/results/_engine_feature_cache.npz（ablation_engine_features.py 生成）
输出：experiments/results/affine_02pct_reproduction.json
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"
OUT = PROJECT / "experiments" / "results" / "affine_02pct_reproduction.json"

PHYSICS_IDX = 10          # 缓存特征第 10 列 = M_net（见 ablation_engine_features.FEATURE_NAMES）
RNG_SEED = 42
PAPER_L1_RMSE = 21.996    # ablation_linear_baseline.json: L1_OLS_residual_on_Mnet
PAPER_GBM_RMSE = 21.958   # 同上: GBM_full_model_A（同训练子集重训）
PAPER_DELTA_PCT = 0.172   # |21.996 - 21.958| / 21.958 * 100


def log(m=""):
    print(m, flush=True)


def main():
    t0 = time.time()
    log("=" * 84)
    log("复现论文 0.2%：两参数 OLS(M_net) vs 重训 GBM(15 特征)，留出 49,002 帧")
    log("=" * 84)

    if not CACHE.exists():
        log(f"[FAIL] 缓存不存在: {CACHE}")
        return 1
    z = np.load(CACHE, allow_pickle=True)
    Ftr, ytr = z["Ftr"], z["ytr"]
    Fev, yev, keep_ev = z["Fev"], z["yev"], z["keep_ev"]
    Mraw_ev, Mcorr_ev, GT_ev = z["Mraw_ev"], z["Mcorr_ev"], z["GT_ev"]
    m = keep_ev & (GT_ev != 0)
    log(f"训练帧 {Ftr.shape[0]:,} / 留出帧 {len(GT_ev):,}（论文口径掩码 {int(m.sum()):,}）")

    # ── 与 ablation_linear_baseline.py 完全相同的划分与拟合子集 ──
    idx = np.arange(Ftr.shape[0])
    tr_idx, _ = train_test_split(idx, test_size=0.10, random_state=RNG_SEED)
    Xa, ya = Ftr[tr_idx], ytr[tr_idx]

    # ── L1: OLS residual ~ M_net（2 参数）──
    c, d = np.polyfit(Xa[:, PHYSICS_IDX], ya, 1)
    pred_l1_ev = c * Fev[:, PHYSICS_IDX] + d
    est_l1 = Mraw_ev + pred_l1_ev
    rmse_l1 = float(np.sqrt(np.mean((est_l1[m] - GT_ev[m]) ** 2)))

    # ── GBM: 同训练子集、同超参数重训（ablation_linear_baseline.fit_hgb）──
    log("训练对照 GBM A（HistGB, max_iter=200, depth=6, lr=0.05, seed=42）...")
    gbm = HistGradientBoostingRegressor(
        max_iter=200, max_depth=6, learning_rate=0.05,
        min_samples_leaf=5, l2_regularization=0.1,
        early_stopping=True, validation_fraction=0.1,
        n_iter_no_change=15, random_state=RNG_SEED, verbose=0,
    )
    gbm.fit(Xa, ya)
    est_gbm = Mraw_ev + gbm.predict(Fev)
    rmse_gbm = float(np.sqrt(np.mean((est_gbm[m] - GT_ev[m]) ** 2)))

    delta_pct = 100.0 * (rmse_l1 - rmse_gbm) / rmse_gbm

    # ── 参照：已发布模型在这条（未截断）重建管线下的表现 ──
    import pickle
    pub = pickle.load(open(PROJECT / "core" / "models" / "gbm_correction_heldout.pkl", "rb"))["model"]
    est_pub = Mraw_ev + pub.predict(Fev)
    rmse_pub = float(np.sqrt(np.mean((est_pub[m] - GT_ev[m]) ** 2)))
    # 引擎截断后的输出（缓存里的 Mcorr_ev）
    rmse_engine = float(np.sqrt(np.mean((Mcorr_ev[m] - GT_ev[m]) ** 2)))

    # ── 参照：仿射系数若直接在留出帧上拟合（in-sample，最优 2 参数）──
    c2, d2 = np.polyfit(Fev[m, PHYSICS_IDX], GT_ev[m] - Mraw_ev[m], 1)
    est_l1_insample = Mraw_ev + (c2 * Fev[:, PHYSICS_IDX] + d2)
    rmse_l1_in = float(np.sqrt(np.mean((est_l1_insample[m] - GT_ev[m]) ** 2)))
    # 仿射输出与已发布模型输出的距离（D2 口径）
    d2_out = float(np.sqrt(np.mean((est_l1_insample - est_pub) ** 2)))

    log("")
    log(f"  L1  两参数 OLS(M_net)   RMSE = {rmse_l1:.3f}  (论文 22.00)"
        f"   相对误差 {100*abs(rmse_l1-PAPER_L1_RMSE)/PAPER_L1_RMSE:.3f}%")
    log(f"  GBM 重训 15 特征        RMSE = {rmse_gbm:.3f}  (论文 21.96)"
        f"   相对误差 {100*abs(rmse_gbm-PAPER_GBM_RMSE)/PAPER_GBM_RMSE:.3f}%")
    log(f"  => 两参数复现误差 = |{rmse_l1:.3f} - {rmse_gbm:.3f}| / {rmse_gbm:.3f}"
        f" = {delta_pct:.3f}%   (论文 0.2%)")
    log("")
    log("  [口径对照] 同一缓存、同 49,002 帧上的其他管线：")
    log(f"    已发布模型 · 未截断重建        RMSE = {rmse_pub:.3f}")
    log(f"    已发布模型 · 引擎截断后(论文主结果) RMSE = {rmse_engine:.3f}  (论文 24.533)")
    log(f"    仿射 · 留出帧 in-sample 拟合    RMSE = {rmse_l1_in:.3f}")
    log(f"    仿射(in-sample) vs 已发布模型   Δ = {100*(rmse_l1_in-rmse_pub)/rmse_pub:+.3f}%")
    log(f"    仿射 vs 引擎截断输出            Δ = {100*(rmse_l1_in-rmse_engine)/rmse_engine:+.3f}%")
    log(f"    输出距离 RMSE(affine - published) = {d2_out:.3f} N·m "
        f"({100*d2_out/rmse_pub:.1f}% of published RMSE)")

    ok = (abs(rmse_l1 - PAPER_L1_RMSE) / PAPER_L1_RMSE < 0.005
          and abs(rmse_gbm - PAPER_GBM_RMSE) / PAPER_GBM_RMSE < 0.005)
    log("")
    log(f"  结论: {'[PASS] 0.2% 口径已复现' if ok else '[FAIL] 未复现，需排查'}")

    out = {
        "meta": {
            "script": "experiments/verify_affine_02pct.py",
            "purpose": ("reproduce the paper's 0.2% claim = two-parameter OLS on M_net matches the "
                        "full 15-feature GBM within 0.2% on the 49,002 held-out AB06 frames"),
            "cache": str(CACHE.relative_to(PROJECT)),
            "split_seed": RNG_SEED,
            "protocol": ("fit affine (2 params) and retrain GBM on the same 90% training subset "
                         "(Ftr[tr_idx]); evaluate both on held-out split0+1 frames with GT != 0; "
                         "reconstruction path Mraw + prediction (NO engine clip)"),
            "why_not_engine_path": ("BiomechEngine clips the correction to [-torq_max_ham/2, "
                                    "+torq_max_quad/2] (biomech_engine.py:1427; AB06: -93.5 N·m), "
                                    "which the ablation reconstruction omits. The published "
                                    "headline 24.533/26.78 come from the clipped engine path; "
                                    "22.00/21.96 come from the unclipped reconstruction path."),
        },
        "reproduced": {
            "l1_rmse_paper": PAPER_L1_RMSE, "l1_rmse_measured": round(rmse_l1, 4),
            "gbm_rmse_paper": PAPER_GBM_RMSE, "gbm_rmse_measured": round(rmse_gbm, 4),
            "delta_pct": round(delta_pct, 4),
        },
        "paper_delta_pct": PAPER_DELTA_PCT,
        "pipeline_comparison": {
            "published_model_unclipped_rmse": round(rmse_pub, 4),
            "published_model_engine_clipped_rmse": round(rmse_engine, 4),
            "affine_insample_rmse": round(rmse_l1_in, 4),
            "affine_vs_published_unclipped_pct": round(100 * (rmse_l1_in - rmse_pub) / rmse_pub, 3),
            "affine_vs_engine_clipped_pct": round(100 * (rmse_l1_in - rmse_engine) / rmse_engine, 3),
            "output_distance_affine_vs_published_Nm": round(d2_out, 3),
            "output_distance_pct_of_published_rmse": round(100 * d2_out / rmse_pub, 1),
        },
        "n_frames_evaluated": int(m.sum()),
        "all_pass": bool(ok),
        "elapsed_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    log(f"-> {OUT}")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
