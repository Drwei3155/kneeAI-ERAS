#!/usr/bin/env python3
"""
ablation_calibration_route.py — 用一次标定替代 GBM 校正? 数值可行性与前提
================================================================================
动机
----------------------------------------------------------------------------
消融已证明 (见 消融实验报告_纯ML对照与特征重要性.md §4):
    GBM 残差校正 ≈ 对物理输出 M_net 的**全局线性压缩** est = 0.079·M_net + 5.73,
    一个 2 参数线性模型即可逼近到 0.2% 以内。
论文据此提出下一步路线: 用一次 5 秒最大等长收缩 (MVIC) 标定替代 GBM。
本脚本检验该路线在**本数据上的数值上界**, 并明确它成立所需的前提。

三个层次的问题 (逐层加严)
----------------------------------------------------------------------------
Q1 上界: 若允许用**整段留出数据**拟合一个全局缩放 α, 物理模型能到什么精度?
         (这是"受试者级单一标定"的理想上界, 不可实际部署, 仅供定界)
Q2 现实: 若只用一个 trial 标定 α, 再套用到**其他** trial, 精度如何?
         (leave-one-out: 对第 i 个 trial, 用其余 96 个 trial 拟合 α)
         —— 这才是"一次 MVIC 标定后做随访测量"的真实结构。
Q3 前提: trial 间最优 α 是否稳定?
         —— 若 α 在 trial 间高度可变, 则"一次标定"结构上不成立,
            无论用 MVIC 还是用别的信号, 都必须每次重新标定。

关键定义
----------------------------------------------------------------------------
物理模型输出 M_net 已系统性高估约 12.6 倍 (消融 §2/§4)。因此标定的本质是
估计一个把 M_net 拉回真实尺度的因子。模型形式取

    est = alpha * M_net + beta

- alpha, beta 由标定得到 (beta 允许存在, 因残差 OLS 截距非零)
- 若只用单一 MVIC 则 alpha 可解释为 MVIC_true / MVIC_model, beta 需另行处理;
  本脚本同时报告 beta=0 的单参数版本, 以分离"纯尺度"与"尺度+偏置"。

输出: experiments/results/ablation_calibration_route.json
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy import stats

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"
OUT_JSON = PROJECT / "experiments" / "results" / "ablation_calibration_route.json"

GBM_POOLED_RMSE = 24.533      # 论文 §3.2 (final_analysis.json)
GBM_TRIAL_RMSE = 26.779       # 论文 §3.2 trial 级均值
ML_RETRAIN_RMSE = 21.958      # 消融表 1 条件 A (同帧集, 残差口径)


def log(m=""):
    print(m, flush=True)


def fit_ab(x, y):
    """最小二乘拟合 est = a*x + b, 返回 (a, b)。"""
    A = np.column_stack([x, np.ones_like(x)])
    sol, *_ = np.linalg.lstsq(A, y, rcond=None)
    return float(sol[0]), float(sol[1])


def fit_a_only(x, y):
    """仅尺度 (beta=0): a = <x,y>/<x,x>。"""
    d = float(np.dot(x, x))
    return float(np.dot(x, y) / d) if d > 0 else 0.0


def rmse(p, y):
    return float(np.sqrt(np.mean((np.asarray(p) - np.asarray(y)) ** 2)))


def main():
    log("=" * 80)
    log("标定路线检验: 一次标定能否替代 GBM 校正")
    log("=" * 80)

    z = np.load(CACHE, allow_pickle=True)
    Mraw_ev, GT_ev = z["Mraw_ev"], z["GT_ev"]
    seg = z["seg_ev"]
    keep = np.zeros(len(Mraw_ev), dtype=bool)
    off = 0
    for n in seg:
        keep[off:off + n] = True
        off += n
    m = keep & (GT_ev != 0)          # 论文口径
    log(f"\n留出帧: {int(keep.sum()):,}  论文口径帧: {int(m.sum()):,}  "
        f"trials: {len(seg)}")

    # trial 分段索引
    bounds, off = [], 0
    for n in seg:
        bounds.append((off, off + n))
        off += n

    result = {"meta": {
        "purpose": "test whether a single per-subject calibration can replace the GBM correction",
        "n_trials": int(len(seg)),
        "n_frames_paper_mask": int(m.sum()),
        "gbm_pooled_rmse_reference": GBM_POOLED_RMSE,
        "gbm_trial_rmse_reference": GBM_TRIAL_RMSE,
        "ml_retrain_rmse_reference": ML_RETRAIN_RMSE,
    }}

    # ── 基线: 未标定的物理模型 ──
    base_pooled = rmse(Mraw_ev[m], GT_ev[m])
    log(f"\n[基线] 未校正物理模型 pooled RMSE = {base_pooled:.3f} N·m")
    result["baseline_uncorrected"] = {"pooled_rmse": base_pooled}

    # ── Q1: 全局缩放上界 (用全部留出数据拟合, 仅作上界) ──
    log("\n[Q1] 全局缩放上界 (用整段留出数据拟合, 仅供定界) ...")
    a2, b2 = fit_ab(Mraw_ev[m], GT_ev[m])
    a1 = fit_a_only(Mraw_ev[m], GT_ev[m])
    q1_2p = rmse(a2 * Mraw_ev[m] + b2, GT_ev[m])
    q1_1p = rmse(a1 * Mraw_ev[m], GT_ev[m])
    log(f"  2 参数 (a·M+b): a={a2:.4f} b={b2:.3f}  -> pooled RMSE = {q1_2p:.3f}")
    log(f"  1 参数 (仅尺度): a={a1:.4f}            -> pooled RMSE = {q1_1p:.3f}")
    log(f"  GBM (论文)                              -> pooled RMSE = {GBM_POOLED_RMSE:.3f}")
    log(f"  相对未校正: 2 参数降低 {100*(1-q1_2p/base_pooled):.1f}%")
    result["Q1_global_oracle"] = {
        "two_param": {"alpha": a2, "beta": b2, "pooled_rmse": q1_2p},
        "scale_only": {"alpha": a1, "pooled_rmse": q1_1p},
        "gbm_reference_pooled_rmse": GBM_POOLED_RMSE,
        "improvement_vs_uncorrected_pct": float(100 * (1 - q1_2p / base_pooled)),
    }

    # ── Q2: leave-one-trial-out 标定 (现实结构) ──
    log("\n[Q2] Leave-one-trial-out: 用其余 96 个 trial 标定, 套用到当前 trial ...")
    loo_cal_pred = np.full(len(Mraw_ev), np.nan)
    loo_mvic_pred = np.full(len(Mraw_ev), np.nan)
    alphas_loo, betas_loo = [], []
    for i, (s, e) in enumerate(bounds):
        other = np.ones(len(Mraw_ev), dtype=bool)
        other[s:e] = False
        other &= m
        if other.sum() < 100:
            continue
        ai, bi = fit_ab(Mraw_ev[other], GT_ev[other])
        alphas_loo.append(ai); betas_loo.append(bi)
        loo_cal_pred[s:e] = ai * Mraw_ev[s:e] + bi
        # 单参数 (纯 MVIC 尺度) 版本
        ao = fit_a_only(Mraw_ev[other], GT_ev[other])
        loo_mvic_pred[s:e] = ao * Mraw_ev[s:e]

    ok = ~np.isnan(loo_cal_pred) & m
    q2_cal = rmse(loo_cal_pred[ok], GT_ev[ok])
    ok2 = ~np.isnan(loo_mvic_pred) & m
    q2_mvic = rmse(loo_mvic_pred[ok2], GT_ev[ok2])
    log(f"  LOO 标定 2 参数 (a·M+b)  -> pooled RMSE = {q2_cal:.3f} N·m")
    log(f"  LOO 标定 1 参数 (仅尺度)  -> pooled RMSE = {q2_mvic:.3f} N·m")
    log(f"  GBM (论文)                -> pooled RMSE = {GBM_POOLED_RMSE:.3f} N·m")
    log(f"  ML 重训对照 A              -> pooled RMSE(残差口径) = {ML_RETRAIN_RMSE:.3f} N·m")
    result["Q2_leave_one_trial_out"] = {
        "calibrated_2param_pooled_rmse": q2_cal,
        "mvic_scale_only_pooled_rmse": q2_mvic,
        "gbm_pooled_rmse": GBM_POOLED_RMSE,
        "ml_retrain_pooled_rmse": ML_RETRAIN_RMSE,
        "alpha_mean": float(np.mean(alphas_loo)),
        "alpha_sd": float(np.std(alphas_loo, ddof=1)),
        "beta_mean": float(np.mean(betas_loo)),
        "beta_sd": float(np.std(betas_loo, ddof=1)),
    }

    # ── Q3: trial 间最优 α 的稳定性 ──
    log("\n[Q3] 每个 trial 各自最优的 α (检验'一次标定'的结构前提) ...")
    a_i, b_i, r_i = [], [], []
    for i, (s, e) in enumerate(bounds):
        mm = m[s:e]
        if mm.sum() < 20:
            continue
        x, y = Mraw_ev[s:e][mm], GT_ev[s:e][mm]
        ai, bi = fit_ab(x, y)
        a_i.append(ai); b_i.append(bi); r_i.append(rmse(ai * x + bi, y))
    a_i = np.array(a_i); b_i = np.array(b_i); r_i = np.array(r_i)
    log(f"  n={a_i.size} trials")
    log(f"  最优 α: 均值={a_i.mean():.4f}  SD={a_i.std(ddof=1):.4f}  "
        f"CV={100*a_i.std(ddof=1)/abs(a_i.mean()):.1f}%")
    log(f"         范围=[{a_i.min():.4f}, {a_i.max():.4f}]   "
        f"四分位=[{np.percentile(a_i,25):.4f}, {np.percentile(a_i,75):.4f}]")
    log(f"  最优 β: 均值={b_i.mean():.3f}  SD={b_i.std(ddof=1):.3f}")
    log(f"  各 trial 用各自最优 α 后的 RMSE = {r_i.mean():.2f} ± {r_i.std(ddof=1):.2f} N·m "
        f"(对比 GBM trial 级 {GBM_TRIAL_RMSE:.2f})")
    result["Q3_alpha_stability"] = {
        "n_trials": int(a_i.size),
        "alpha_mean": float(a_i.mean()), "alpha_sd": float(a_i.std(ddof=1)),
        "alpha_cv_pct": float(100 * a_i.std(ddof=1) / abs(a_i.mean())),
        "alpha_min": float(a_i.min()), "alpha_max": float(a_i.max()),
        "alpha_p25": float(np.percentile(a_i, 25)),
        "alpha_p75": float(np.percentile(a_i, 75)),
        "beta_mean": float(b_i.mean()), "beta_sd": float(b_i.std(ddof=1)),
        "per_trial_selfcal_rmse_mean": float(r_i.mean()),
        "per_trial_selfcal_rmse_sd": float(r_i.std(ddof=1)),
    }

    # 诊断: 若 α 是常数, 用中位数 α 能达到什么水平?
    a_med = float(np.median(alphas_loo)) if alphas_loo else float(np.median(a_i))
    b_med = 0.0
    fixed_pred = a_med * Mraw_ev[m]
    q_fixed = rmse(fixed_pred, GT_ev[m])
    log(f"\n  [诊断] 固定 α=中位数({a_med:.4f}), beta=0 的纯尺度校正:")
    log(f"         pooled RMSE = {q_fixed:.3f} N·m")
    result["Q3b_fixed_median_alpha"] = {"alpha": a_med, "pooled_rmse": q_fixed}

    # ── 结论摘要 ──
    log("\n" + "=" * 80)
    log("结论摘要 (pooled RMSE, N·m)")
    log("=" * 80)
    log(f"  未校正物理模型                 {base_pooled:8.3f}")
    log(f"  单参数纯尺度标定 (固定中位 α)     {q_fixed:8.3f}")
    log(f"  LOO 单参数标定 (仅尺度)          {q2_mvic:8.3f}")
    log(f"  LOO 两参数标定 (尺度+偏置)       {q2_cal:8.3f}")
    log(f"  全局 oracle 两参数 (上界)        {q1_2p:8.3f}")
    log(f"  GBM 校正 (论文基准)             {GBM_POOLED_RMSE:8.3f}")
    log(f"  ML 重训对照 A (同帧集)           {ML_RETRAIN_RMSE:8.3f}")
    log("")
    better = q1_2p < GBM_POOLED_RMSE
    log(f"  标定上界是否优于 GBM: {'是' if better else '否'}  "
        f"({q1_2p:.3f} vs {GBM_POOLED_RMSE:.3f})")
    log(f"  LOO 现实标定是否优于 GBM: "
        f"{'是' if q2_cal < GBM_POOLED_RMSE else '否'}  "
        f"({q2_cal:.3f} vs {GBM_POOLED_RMSE:.3f})")
    result["conclusion"] = {
        "oracle_beats_gbm": bool(better),
        "loo_beats_gbm": bool(q2_cal < GBM_POOLED_RMSE),
        "alpha_cv_pct": float(100 * a_i.std(ddof=1) / abs(a_i.mean())),
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n-> {OUT_JSON}")


if __name__ == "__main__":
    main()
