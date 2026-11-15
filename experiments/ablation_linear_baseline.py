#!/usr/bin/env python3
"""
ablation_linear_baseline.py — 线性基准: ML 到底学到了什么?
==================================================================
置换重要性显示 M_net 的 |ΔRMSE| = 37.92 N·m, 是 13 个运动学特征之和
(22.85) 的 1.7 倍, 是最强单个运动学特征的 7 倍以上。这提示 GBM 的
残差校正本质上主要是对物理输出 M_net 的一个**单调压缩变换**, 而非
复杂的状态依赖非线性。

本脚本用最朴素的模型检验该假设:
    L1: OLS  residual ~ M_net                 (1 个参数 + 截距)
    L2: OLS  residual ~ [M_net, GRF/100]      (2 个特征)
    L3: OLS  residual ~ 全部 15 个特征
    GBM: 完整模型 A (参照)
若 L1 已接近 GBM, 则"梯度提升"的复杂度未带来实质收益, 校正能力主要
来自对物理输出的重新缩放 —— 这正是论文 §4.2 所述压缩机制的定量证据。

输出: experiments/results/ablation_linear_baseline.json
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"
OUT_JSON = PROJECT / "experiments" / "results" / "ablation_linear_baseline.json"

PHYSICS_IDX = [10, 11]
KINEMATIC_IDX = [i for i in range(15) if i not in PHYSICS_IDX]
RNG_SEED = 42


def log(m=""):
    print(m, flush=True)


def fit_hgb(X, y):
    m = HistGradientBoostingRegressor(
        max_iter=200, max_depth=6, learning_rate=0.05,
        min_samples_leaf=5, l2_regularization=0.1,
        early_stopping=True, validation_fraction=0.1,
        n_iter_no_change=15, random_state=RNG_SEED, verbose=0,
    )
    m.fit(X, y)
    return m


def main():
    log("=" * 78)
    log("线性基准 vs GBM: 校正模型到底学到了什么")
    log("=" * 78)

    z = np.load(CACHE, allow_pickle=True)
    Ftr, ytr = z["Ftr"], z["ytr"]
    Fev, yev, keep_ev = z["Fev"], z["yev"], z["keep_ev"]
    Mraw_ev, GT_ev = z["Mraw_ev"], z["GT_ev"]
    m_use = keep_ev & (GT_ev != 0)

    idx = np.arange(Ftr.shape[0])
    tr_idx, _ = train_test_split(idx, test_size=0.10, random_state=RNG_SEED)
    # 与 ablation_symmetric_control.py 使用**同一拟合子集** (完整 90%),
    # 以保证论文表 1 中 A / L1 / L4 三行同源、可直接比较。
    Xa, ya = Ftr[tr_idx], ytr[tr_idx]

    def ev(pred):
        err = pred - yev
        est = Mraw_ev + pred
        return {
            "rmse": float(np.sqrt(np.mean(err[m_use] ** 2))),
            "mae": float(np.mean(np.abs(err[m_use]))),
            "bias": float(np.mean(err[m_use])),
            "r_corr_resid": float(stats.pearsonr(pred[m_use], yev[m_use])[0]),
            "r_est_gt": float(stats.pearsonr(est[m_use], GT_ev[m_use])[0]),
            "n_params": None,
        }

    rows = {}

    # L1: 仅 M_net
    l1 = LinearRegression().fit(Xa[:, [PHYSICS_IDX[0]]], ya)
    r1 = ev(l1.predict(Fev[:, [PHYSICS_IDX[0]]])) 
    r1["coef"] = [float(c) for c in l1.coef_]
    r1["intercept"] = float(l1.intercept_)
    r1["n_params"] = 2
    rows["L1_OLS_residual_on_Mnet"] = r1

    # L2: M_net + GRF
    l2 = LinearRegression().fit(Xa[:, PHYSICS_IDX], ya)
    r2 = ev(l2.predict(Fev[:, PHYSICS_IDX]))
    r2["coef"] = [float(c) for c in l2.coef_]
    r2["intercept"] = float(l2.intercept_)
    r2["n_params"] = 3
    rows["L2_OLS_residual_on_physics"] = r2

    # L3: 全部 15 特征 (原始尺度下严重共线 -> 需标准化, 否则数值不稳定)
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    l3 = make_pipeline(StandardScaler(), LinearRegression()).fit(Xa, ya)
    r3 = ev(l3.predict(Fev))
    r3["n_params"] = 16
    r3["note"] = "standardised; unscaled OLS on all 15 features is numerically unstable (condition number ~1e10)"
    rows["L3_OLS_residual_on_all15"] = r3

    # L4: 截距仅 (全局常数校正)
    l4 = LinearRegression().fit(np.zeros((len(ya), 1)), ya)
    r4 = ev(np.full(len(yev), l4.intercept_))
    r4["n_params"] = 1
    rows["L4_constant_offset_only"] = r4

    # GBM 参照
    g = fit_hgb(Xa, ya)
    rg = ev(g.predict(Fev))
    rg["n_params"] = "nonparametric (n_iter=200)"
    rows["GBM_full_model_A"] = rg

    log(f"\n  {'模型':<34}{'RMSE':>9}{'MAE':>9}{'r(corr,res)':>13}{'参数':>7}")
    for k, d in rows.items():
        np_ = d["n_params"]
        log(f"  {k:<34}{d['rmse']:>9.3f}{d['mae']:>9.3f}"
            f"{d['r_corr_resid']:>13.4f}{str(np_):>7}")

    log(f"\n  L1 拟合: residual = {r1['coef'][0]:.4f} * M_net + {r1['intercept']:.3f}")
    log(f"  -> 斜率 {r1['coef'][0]:.4f} 即残差被压缩的比例; 截距 {r1['intercept']:.2f} N·m")
    log(f"\n  GBM - L1  = {rg['rmse']-r1['rmse']:+.3f} N·m "
        f"({100*(rg['rmse']-r1['rmse'])/r1['rmse']:+.2f}% 相对 L1)")
    log(f"  GBM - L2  = {rg['rmse']-r2['rmse']:+.3f} N·m")
    log(f"  L1  - 常数校正 = {r1['rmse']-r4['rmse']:+.3f} N·m")

    result = {
        "meta": {
            "purpose": "test whether the GBM correction is essentially a compressive rescaling of M_net",
            "eval_frames_used": int(m_use.sum()),
            "split_seed": RNG_SEED,
        },
        "models": rows,
        "interpretation": {
            "L1_slope": float(r1["coef"][0]),
            "L1_intercept": float(r1["intercept"]),
            "GBM_minus_L1_rmse": float(rg["rmse"] - r1["rmse"]),
            "GBM_minus_L1_pct_of_L1": float(100 * (rg["rmse"] - r1["rmse"]) / r1["rmse"]),
        },
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n-> {OUT_JSON}")


if __name__ == "__main__":
    main()
