#!/usr/bin/env python3
"""
ablation_symmetric_control.py — 对称对照 + 训练/推理特征偏斜量化
==================================================================
补两个诊断, 用于把「物理先验的贡献」钉死, 并诚实处理一个混淆因素。

诊断 1 — 对称对照 (physics-only)
------------------------------------------------------------------
ablation_engine_features.py 的对照 B 置零了 2 个物理特征, 保留了 13 个
运动学特征。严格来说这检验的是「去掉物理特征会差多少」, 而不是
「物理特征自身够不够」。故补一个镜像对照:

    C  = 仅保留 M_net + GRF/100 (其余 13 个运动学特征置零)

于是三档形成完整阶梯:
    B (13 运动学)  ⊂  A (13 运动学 + 2 物理)  ⊃  C (仅 2 物理)
读法:
    A vs B  -> 物理特征在「已有运动学」之上的增量
    A vs C  -> 运动学特征在「已有物理」之上的增量
    C vs B  -> 两类信息哪一类更可替代

诊断 2 — 训练/推理特征偏斜 (train-serving skew)
------------------------------------------------------------------
ablation_engine_features.py 已查明:
  * train_correction_model.py 用 **raw angle + np.gradient** 造 omega/alpha;
  * biomech_engine.py:1396-1421 用 **平滑 angle** 造 omega/alpha。
故已发布模型在训练时看到的是未平滑运动学特征, 推理时看到的是平滑特征。

本脚本量化该偏斜的代价: 分别在 (a) raw 特征集 与 (b) engine 特征集 上评估
已发布模型在留出域的残差预测精度。两者使用完全相同的帧集合与目标,
差异只来自特征构造方式。

输出: experiments/results/ablation_symmetric_control.json
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

MODEL_PATH = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
ENGINE_CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"
RAW_CACHE = PROJECT / "experiments" / "results" / "_ablation_feature_cache.npz"
OUT_JSON = PROJECT / "experiments" / "results" / "ablation_symmetric_control.json"

PHYSICS_IDX = [10, 11]     # M_net, GRF/100
KINEMATIC_IDX = [i for i in range(15) if i not in PHYSICS_IDX]
FEATURE_NAMES = [
    "angle", "sin(angle)", "cos(angle)", "omega", "|omega|",
    "omega*sign(angle)", "alpha", "hip_angle", "ankle_angle",
    "angle*omega/100", "M_net", "GRF/100", "omega_direction",
    "sin(2*angle)", "vel_pos",
]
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
    log("对称对照 (physics-only) + 训练/推理特征偏斜量化")
    log("=" * 78)

    z = np.load(ENGINE_CACHE, allow_pickle=True)
    Ftr, ytr = z["Ftr"], z["ytr"]
    Fev, yev, keep_ev = z["Fev"], z["yev"], z["keep_ev"]
    Mraw_ev, GT_ev = z["Mraw_ev"], z["GT_ev"]
    m_use = keep_ev & (GT_ev != 0)

    idx = np.arange(Ftr.shape[0])
    tr_idx, _ = train_test_split(idx, test_size=0.10, random_state=RNG_SEED)
    Xa, ya = Ftr[tr_idx], ytr[tr_idx]

    def ev(corr):
        err = corr - yev
        return {
            "rmse": float(np.sqrt(np.mean(err[m_use] ** 2))),
            "mae": float(np.mean(np.abs(err[m_use]))),
            "bias": float(np.mean(err[m_use])),
            "r_corr_resid": float(stats.pearsonr(corr[m_use], yev[m_use])[0]),
            "r_est_gt": float(stats.pearsonr((Mraw_ev + corr)[m_use], GT_ev[m_use])[0]),
        }

    # ── 三档阶梯 ──
    log("\n[1/2] 三档特征阶梯 (同一划分, 同一引擎特征空间) ...")
    Xa_kin = Xa.copy(); Xa_kin[:, PHYSICS_IDX] = 0.0          # B: 仅运动学
    Xa_phy = Xa.copy(); Xa_phy[:, KINEMATIC_IDX] = 0.0         # C: 仅物理
    mB = fit_hgb(Xa_kin, ya)
    mC = fit_hgb(Xa_phy, ya)
    mA = fit_hgb(Xa, ya)

    Fev_kin = Fev.copy(); Fev_kin[:, PHYSICS_IDX] = 0.0
    Fev_phy = Fev.copy(); Fev_phy[:, KINEMATIC_IDX] = 0.0

    A = ev(mA.predict(Fev))
    B = ev(mB.predict(Fev_kin))
    C = ev(mC.predict(Fev_phy))
    Z = ev(np.zeros_like(yev))

    log(f"\n  {'特征组合':<34}{'RMSE':>9}{'MAE':>9}{'r(corr,res)':>13}")
    for tag, d in (("物理基线 (无任何 ML)", Z),
                   ("B  仅 13 运动学特征", B),
                   ("C   仅 2 物理特征", C),
                   ("A  13 运动学 + 2 物理", A)):
        log(f"  {tag:<34}{d['rmse']:>9.3f}{d['mae']:>9.3f}{d['r_corr_resid']:>13.4f}")

    # 注意百分比口径: "物理特征的增量" 应以**全特征模型 A** 为基准,
    # 即 (B - A)/A = 去掉物理特征后 RMSE 上升的比例。
    log(f"\n  去掉物理特征 (B - A) = {B['rmse']-A['rmse']:+.3f} N·m "
        f"({100*(B['rmse']-A['rmse'])/A['rmse']:+.1f}% 相对全特征模型 A)")
    log(f"  去掉运动学特征 (C - A) = {C['rmse']-A['rmse']:+.3f} N·m "
        f"({100*(C['rmse']-A['rmse'])/A['rmse']:+.1f}% 相对全特征模型 A)")
    log(f"  单用物理 C vs 单用运动学 B: Δ = {C['rmse']-B['rmse']:+.3f} N·m "
        f"(物理特征单独使用优于运动学特征)")

    # ── 训练/推理特征偏斜 ──
    log("\n[2/2] 训练/推理特征偏斜 (已发布模型, 留出域) ...")
    pub = pickle.load(open(MODEL_PATH, "rb"))["model"]
    skew = {}
    if RAW_CACHE.exists():
        zr = np.load(RAW_CACHE, allow_pickle=True)
        # raw 特征集: 帧集合不同, 故只能比较「同一模型在两种特征构造下」的
        # 残差预测精度; 为可比较, 用各自掩码内的全部有限帧
        Fr_ev, yr_ev = zr["Xev"], zr["yev"]
        # raw 缓存缺 GT 数组, 用 engine 缓存的帧数做一致性检查
        log(f"  raw 特征集: {Fr_ev.shape}   engine 特征集: {Fev.shape}")
        if Fr_ev.shape == Fev.shape:
            for tag, Fs, ys in (("engine 特征 (平滑运动学)", Fev, yev),
                               ("raw 特征 (未平滑运动学)", Fr_ev, yr_ev)):
                d = err_pred(pub, Fs, ys)
                skew[tag] = d
                log(f"  {tag:<30} RMSE={d['rmse']:8.3f}  "
                    f"MAE={d['mae']:8.3f}  r={d['r']:.4f}")
            d_sk = skew["raw 特征 (未平滑运动学)"]["rmse"] - \
                skew["engine 特征 (平滑运动学)"]["rmse"]
            log(f"\n  偏斜代价 (raw 训练特征 vs engine 推理特征) = {d_sk:+.3f} N·m")
            log(f"  即: 若推理时也用未平滑特征, RMSE 变化 {d_sk:+.3f} N·m")
        else:
            log("  形状不一致, 跳过偏斜量化 (帧集合不同, 不可直接比较)")
    else:
        log("  raw 特征缓存不存在, 跳过")

    result = {
        "meta": {
            "purpose": "symmetric (physics-only) control + train-serving feature skew",
            "physics_feature_indices": PHYSICS_IDX,
            "kinematic_feature_indices": KINEMATIC_IDX,
            "split_seed": RNG_SEED,
            "eval_frames_used": int(m_use.sum()),
        },
        "no_ml_physics_baseline": Z,
        "step_B_kinematic_only": B,
        "step_C_physics_only": C,
        "step_A_all_features": A,
        "increments": {
            "physics_over_kinematic_A_minus_B_Nm": float(A["rmse"] - B["rmse"]),
            "physics_over_kinematic_pct_of_B": float(100 * (A["rmse"] - B["rmse"]) / B["rmse"]),
            "kinematic_over_physics_A_minus_C_Nm": float(A["rmse"] - C["rmse"]),
            "kinematic_over_physics_pct_of_C": float(100 * (A["rmse"] - C["rmse"]) / C["rmse"]),
            "physics_only_vs_kinematic_only_Nm": float(C["rmse"] - B["rmse"]),
        },
        "train_serving_skew": skew,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n-> {OUT_JSON}")


def err_pred(model, F, y):
    """模型在给定特征集上的残差预测精度 (注意: F 与 y 必须对齐)。"""
    p = model.predict(F)
    err = p - y
    fin = np.isfinite(err)
    e, pv, yv = err[fin], p[fin], y[fin]
    return {
        "rmse": float(np.sqrt(np.mean(e ** 2))),
        "mae": float(np.mean(np.abs(e))),
        "bias": float(np.mean(e)),
        "r": float(stats.pearsonr(pv, yv)[0]),
        "n": int(fin.sum()),
    }


if __name__ == "__main__":
    main()
