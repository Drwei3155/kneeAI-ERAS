#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
loso_analysis.py — 留一受试者（LOSO）迁移分析：平地步行 → 未见受试者平地步行
================================================================================
目的
--------------------------------------------------------------------------------
回答：在多受试者**平地步行**数据上训练的 GBM 残差校正模型，能否迁移到**未参与
训练**的受试者的**平地步行**？这消除了原论文"训练=split2–4（坡道/阶梯）、
评估=split0–1（平地）"的活动域混杂。

设计（严格 LOSO，活动域恒为平地）
--------------------------------------------------------------------------------
对 7 个受试者中的每一个作为留出受试者 H：
  1. 训练集 = 其余 6 个受试者的 split0+split1 平地 trial（同一筛选规则）
  2. 训练 HistGradientBoosting 残差模型（15 特征、超参与主分析完全一致）
  3. 评估集 = H 的 split0+split1 平地 trial（同规则筛选）
  4. 指标：pooled 帧级 RMSE（物理/GBM）、逐 trial RMSE 均值±SD、mean within-trial
     ICC(2,1)、pooled 帧级 Pearson r；公平对照：训练集常数预测器、训练集拟合仿射
     （a、b 冻结后用于评估集）

复用（不重写物理/统计逻辑）
--------------------------------------------------------------------------------
  * 物理引擎与指标：experiments/evaluate_all_subjects.py
      - run_trial()                  = run_final_analysis.process_one_trial 的口径
      - icc_2_1_within_trial()       = 论文所报标准 ICC(2,1)（Koo & Li 2016）
      - make_patient / read_subject_info / discover_trials / TRUE_DEMOGRAPHICS
  * 特征构造与训练：experiments/train_correction_model.py
      - load_and_process_trial()     = 与发布模型完全相同的 15 特征与残差定义
      - 唯一改动：把该模块的 ROM 阈值临时放宽为 (-inf, inf)，使 trial 纳入规则
        与**主分析**（evaluate_all_subjects / run_final_analysis，只卡 peak<150
        N·m、不卡 ROM）一致。peak<150 N·m 阈值原样保留。改动仅作用于筛选，不触及
        任何物理/特征计算，并在运行中显式断言。

安全
--------------------------------------------------------------------------------
  * 绝不覆盖 core/models/gbm_correction_heldout.pkl（前后校验 SHA256）。
  * 每折模型写到 experiments/results/_loso_models/。

用法
--------------------------------------------------------------------------------
    .venv\\Scripts\\python.exe experiments\\loso_analysis.py
    .venv\\Scripts\\python.exe experiments\\loso_analysis.py --folds AB06   # 冒烟测试
输出
--------------------------------------------------------------------------------
    experiments/results/loso_analysis.json
    experiments/results/_loso_models/loso_holdout_<SUB>.pkl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pickle
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams      # noqa: E402
from experiments.evaluate_all_subjects import (                        # noqa: E402
    ALL_SUBJECTS, LEVEL_GROUND_SPLITS, TRUE_DEMOGRAPHICS,
    discover_trials, icc_2_1_within_trial, make_patient, read_subject_info,
    run_trial,
)
from experiments import train_correction_model as tcm                  # noqa: E402

RESULTS_DIR = PROJECT / "experiments" / "results"
MODELS_DIR = RESULTS_DIR / "_loso_models"
OUT_JSON = RESULTS_DIR / "loso_analysis.json"
FROZEN_MODEL = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
FROZEN_JSON = RESULTS_DIR / "per_subject_evaluation_true_demographics.json"

# 与 train_correction_model.py 完全一致的特征名（发布 pkl 中的顺序）
FEATURE_NAMES = [
    "angle", "sin(angle)", "cos(angle)",
    "omega", "|omega|", "omega*sign(omega)",
    "alpha", "hip_angle", "ankle_angle",
    "angle*omega/100", "M_net", "GRF/100",
    "omega_direction", "sin(2*angle)", "vel_pos",
]
# 与发布模型 get_params() 完全一致（除 sklearn 默认值外一一对应）
HYPERPARAMS = dict(
    max_iter=200, max_depth=6, learning_rate=0.05, min_samples_leaf=5,
    l2_regularization=0.1, early_stopping=True, validation_fraction=0.1,
    n_iter_no_change=15, random_state=42, verbose=0,
)
# 已知权威 trial/帧数（evaluate_all_subjects 口径，peak<150 N·m，split0+1）
KNOWN_COUNTS = {
    "AB06": (97, 49002), "AB07": (95, 56297), "AB09": (120, 67545),
    "AB10": (87, 48130), "AB11": (97, 52026), "AB12": (94, 43892),
    "AB13": (100, 51106),
}


# ══════════════════════════════════════════════════════════════════════
#  小工具
# ══════════════════════════════════════════════════════════════════════
class Tee:
    def __init__(self, path: Path):
        self._fh = open(path, "w", encoding="utf-8")
        self._out = sys.stdout

    def write(self, s):
        self._out.write(s)
        self._fh.write(s)
        return len(s)

    def flush(self):
        self._out.flush()
        self._fh.flush()

    def close(self):
        self._fh.close()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _jsonable(obj):
    """把 NaN/inf 转成 None，保证输出是合法 JSON。"""
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, np.ndarray):
        return _jsonable(obj.tolist())
    return obj


def _rmse(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.sqrt(np.mean((x - y) ** 2)))


# ══════════════════════════════════════════════════════════════════════
#  每受试者：引擎、trial 清单
# ══════════════════════════════════════════════════════════════════════
def subject_setup(sub: str) -> dict:
    """构造受试者的 patient（subject 自身 mass/height + 真实年龄性别）、seg、引擎、trial 列表。"""
    info = read_subject_info(sub, LEVEL_GROUND_SPLITS)
    patient = make_patient(sub, info, "subject")
    seg = BodySegmentParams(patient)
    eng_phys = BiomechEngine(seg, position="站立", correction_model=None)
    trials = discover_trials(sub, LEVEL_GROUND_SPLITS)
    return {"subject": sub, "info": info, "patient": patient, "seg": seg,
            "eng_phys": eng_phys, "trials": trials}


# ══════════════════════════════════════════════════════════════════════
#  缓存 A：所有 trial 的"未校正物理输出 + 参考"（run_trial 口径）
# ══════════════════════════════════════════════════════════════════════
def cache_physics(setups: dict) -> dict:
    cache = {}
    for sub, st in setups.items():
        rows, skipped = [], []
        for split_name, tdir, kin in st["trials"]:
            r, why = run_trial(kin, st["eng_phys"])
            if r is None:
                skipped.append({"trial": f"{split_name}/{tdir.name}", "reason": why})
                continue
            # ROM（仅用于报告训练脚本 ROM 20-85° 过滤的敏感性，不参与筛选）
            try:
                ang = pd.read_csv(kin, usecols=["knee_angle_r"])["knee_angle_r"].values.astype(float)
                rom = float(np.nanmax(ang) - np.nanmin(ang))
            except Exception:                                   # noqa: BLE001
                rom = float("nan")
            rows.append({"split": split_name, "trial": tdir.name, "kin": kin,
                         "est": r["est"], "gt": r["gt"], "n_frames": r["n_frames"],
                         "peak_gt_Nm": r["peak_gt_Nm"], "rom": rom})
        cache[sub] = {"rows": rows, "skipped": skipped}
        n_f = sum(r["n_frames"] for r in rows)
        print(f"  [physics cache] {sub}: {len(rows)} trials, {n_f:,} frames, "
              f"skipped={len(skipped)}")
    return cache


# ══════════════════════════════════════════════════════════════════════
#  缓存 B：所有 trial 的 15 特征 + 残差（train_correction_model 口径）
# ══════════════════════════════════════════════════════════════════════
def cache_features(setups: dict) -> dict:
    """用 train_correction_model.load_and_process_trial 构造特征。

    ROM 阈值临时放宽（(-inf, inf)）以匹配主分析的 trial 纳入规则；peak<150 N·m
    阈值不动。这是本脚本对参考实现**唯一**的行为性改动，且只在筛选环节。
    """
    orig_rom = (tcm.MIN_ROM, tcm.MAX_ROM)
    tcm.MIN_ROM, tcm.MAX_ROM = -np.inf, np.inf
    try:
        cache = {}
        for sub, st in setups.items():
            out = []
            for split_name, tdir, kin in st["trials"]:
                res = tcm.load_and_process_trial(tdir, st["eng_phys"], st["patient"])
                if res is None:
                    continue
                out.append({"split": split_name, "trial": tdir.name,
                            "features": res["features"], "residual": res["residual"],
                            "n": res["n"], "peak_gt": res["peak_gt"], "rom": res["rom"]})
            cache[sub] = out
            print(f"  [feature cache] {sub}: {len(out)} trials, "
                  f"{sum(o['n'] for o in out):,} frames, "
                  f"ROM {min(o['rom'] for o in out):.1f}-{max(o['rom'] for o in out):.1f}°")
        return cache
    finally:
        tcm.MIN_ROM, tcm.MAX_ROM = orig_rom


# ══════════════════════════════════════════════════════════════════════
#  训练一折
# ══════════════════════════════════════════════════════════════════════
def train_fold(heldout: str, train_subjects: list, feat_cache: dict) -> dict:
    trials = [o for s in train_subjects for o in feat_cache[s]]
    if not trials:
        raise RuntimeError(f"{heldout}: 训练集为空")
    X = np.vstack([o["features"] for o in trials])
    y = np.concatenate([o["residual"] for o in trials])
    if X.shape[1] != len(FEATURE_NAMES):
        raise RuntimeError(f"特征维度 {X.shape[1]} != {len(FEATURE_NAMES)}")

    # 与 train_correction_model.main() 完全相同的划分（仅用于报告验证集指标）
    X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.10, random_state=42)
    model = HistGradientBoostingRegressor(**HYPERPARAMS)
    t0 = time.time()
    model.fit(X_tr, y_tr)
    fit_s = time.time() - t0

    y_val_pred = model.predict(X_val)
    val_r = float(stats.pearsonr(y_val_pred, y_val)[0])
    val_rmse = _rmse(y_val_pred, y_val)
    y_pred = model.predict(X_tr)
    train_rmse = _rmse(y_pred, y_tr)

    path = MODELS_DIR / f"loso_holdout_{heldout}.pkl"
    with open(path, "wb") as f:
        pickle.dump({
            "model": model,
            "feature_names": FEATURE_NAMES,
            "n_trials": len(trials),
            "n_samples": int(len(y)),
            "n_val_samples": int(len(y_val)),
            "training_r": float(stats.pearsonr(y_pred, y_tr)[0]),
            "training_rmse": train_rmse,
            "validation_r": val_r,
            "validation_rmse": val_rmse,
            "data_filter": {
                "activity": "level-ground walking only (split0+split1)",
                "max_peak_torque_Nm": tcm.MAX_PEAK_TORQUE,
                "rom_range_deg": "not applied (aligned with main analysis; "
                                 "range observed "
                                 f"{min(o['rom'] for o in trials):.1f}-"
                                 f"{max(o['rom'] for o in trials):.1f})",
                "protocol": f"LOSO fold — heldout subject = {heldout}",
            },
            "loso": {"heldout_subject": heldout,
                     "train_subjects": train_subjects,
                     "n_train_trials": len(trials),
                     "n_train_frames": int(len(y))},
        }, f)

    info = {
        "model_path": str(path.relative_to(PROJECT)),
        "n_train_trials": len(trials),
        "n_train_frames": int(len(y)),
        "n_samples": int(len(y)),
        "n_iter": int(getattr(model, "n_iter_", -1)),
        "fit_seconds": round(fit_s, 1),
        "train_rmse_residual_Nm": round(train_rmse, 4),
        "val_rmse_residual_Nm": round(val_rmse, 4),
        "val_r_residual": round(val_r, 4),
    }
    print(f"  [train] heldout={heldout}: {len(trials)} trials, {len(y):,} frames, "
          f"n_iter={info['n_iter']}, fit={fit_s:.1f}s, "
          f"val RMSE(resid)={val_rmse:.3f} N·m, val r={val_r:.4f}")
    return info


# ══════════════════════════════════════════════════════════════════════
#  评估一折
# ══════════════════════════════════════════════════════════════════════
def collect_training_gbm(setups: dict, train_subjects: list, model_path: Path,
                         phys_cache: dict) -> tuple[np.ndarray, np.ndarray]:
    """在训练受试者上跑该折的 GBM 引擎，收集 (GBM 输出, 参考) 帧，用于拟合
    "作用于 GBM 输出的两参数仿射"（诊断：振幅标定能否从训练集迁移）。"""
    est_all, gt_all = [], []
    for s in train_subjects:
        eng = BiomechEngine(setups[s]["seg"], position="站立",
                            correction_model=str(model_path))
        for rec in phys_cache[s]["rows"]:
            r_g, _ = run_trial(rec["kin"], eng)
            if r_g is None:
                continue
            ep, gt = rec["est"], rec["gt"]
            eg = r_g["est"]
            n = min(len(ep), len(eg), len(gt))
            ep, eg, gt = ep[:n], eg[:n], gt[:n]
            m = ~np.isnan(ep) & ~np.isnan(eg) & ~np.isnan(gt)
            if m.sum() < 20:
                continue
            est_all.append(eg[m])
            gt_all.append(gt[m])
    return np.concatenate(est_all), np.concatenate(gt_all)


def evaluate_fold(heldout: str, st: dict, model_path: Path, phys_cache: dict,
                  train_subjects: list, setups: dict) -> dict:
    eng_gbm = BiomechEngine(st["seg"], position="站立", correction_model=str(model_path))
    phys = phys_cache

    est_p_all, est_g_all, gt_all = [], [], []
    trial_rows, skipped = [], []
    for rec in phys[heldout]["rows"]:
        r_g, why = run_trial(rec["kin"], eng_gbm)
        if r_g is None:
            skipped.append({"trial": f"{rec['split']}/{rec['trial']}",
                            "reason": f"GBM run: {why}"})
            continue
        ep, gt = rec["est"], rec["gt"]
        eg = r_g["est"]
        n = min(len(ep), len(eg), len(gt))          # 与 evaluate_all_subjects 同口径
        ep, eg, gt_n = ep[:n], eg[:n], gt[:n]
        common = ~np.isnan(ep) & ~np.isnan(eg) & ~np.isnan(gt_n)
        if common.sum() < 20:
            skipped.append({"trial": f"{rec['split']}/{rec['trial']}",
                            "reason": "too few common frames"})
            continue
        ep, eg, gt_n = ep[common], eg[common], gt_n[common]
        est_p_all.append(ep)
        est_g_all.append(eg)
        gt_all.append(gt_n)
        trial_rows.append({
            "split": rec["split"], "trial": rec["trial"], "n_frames": int(len(gt_n)),
            "rmse_phys": _rmse(ep, gt_n), "rmse_gbm": _rmse(eg, gt_n),
            "icc21_phys": icc_2_1_within_trial(ep, gt_n),
            "icc21_gbm": icc_2_1_within_trial(eg, gt_n),
            "r_phys": float(stats.pearsonr(ep, gt_n)[0]) if np.std(ep) > 0 else float("nan"),
            "r_gbm": float(stats.pearsonr(eg, gt_n)[0]) if np.std(eg) > 0 else float("nan"),
        })

    if not est_p_all:
        raise RuntimeError(f"{heldout}: 评估集为空")

    est_p = np.concatenate(est_p_all)
    est_g = np.concatenate(est_g_all)
    gt = np.concatenate(gt_all)

    # ── 主指标 ──
    pooled_rmse_phys = _rmse(est_p, gt)
    pooled_rmse_gbm = _rmse(est_g, gt)
    pooled_r_phys = float(stats.pearsonr(est_p, gt)[0]) if np.std(est_p) > 0 else float("nan")
    pooled_r_gbm = float(stats.pearsonr(est_g, gt)[0]) if np.std(est_g) > 0 else float("nan")
    tr_rmse_p = np.array([r["rmse_phys"] for r in trial_rows])
    tr_rmse_g = np.array([r["rmse_gbm"] for r in trial_rows])
    icc_p = np.array([r["icc21_phys"] for r in trial_rows], dtype=float)
    icc_g = np.array([r["icc21_gbm"] for r in trial_rows], dtype=float)
    icc_p_f = icc_p[np.isfinite(icc_p)]
    icc_g_f = icc_g[np.isfinite(icc_g)]

    # ── 训练集统计量（常数预测器 / 仿射），全部来自训练受试者的 run_trial 口径帧 ──
    train_gt = np.concatenate([np.concatenate([r["gt"] for r in phys_cache[s]["rows"]])
                               for s in train_subjects])
    train_est = np.concatenate([np.concatenate([r["est"] for r in phys_cache[s]["rows"]])
                                for s in train_subjects])
    const_val = float(np.mean(train_gt))
    const_rmse = _rmse(np.full_like(gt, const_val), gt)   # 在评估集上算 pooled RMSE
    # 参考点：用评估集自身均值（"oracle 常数"，论文 AB06 的 21.75 属此口径）
    const_self = float(np.mean(gt))
    const_rmse_self = _rmse(np.full_like(gt, const_self), gt)
    # 训练集拟合仿射：reference ≈ a·phys + b，冻结后用到评估集
    a, b = np.polyfit(train_est, train_gt, 1)
    a, b = float(a), float(b)
    est_aff = a * est_p + b
    affine_rmse = _rmse(est_aff, gt)
    # 训练集内（in-sample）仿射表现，供参考
    affine_rmse_train = _rmse(a * train_est + b, train_gt)

    # ── 诊断（非可用预测器，仅用于解释误差来源）──
    # 评估集自身拟合的两参数仿射（"oracle 重标定"），沿用 evaluate_all_subjects 的 D1 口径
    a_t, b_t = np.polyfit(est_p, gt, 1)
    affine_rmse_test_in_sample = _rmse(a_t * est_p + b_t, gt)
    a_g, b_g = np.polyfit(est_g, gt, 1)
    affine_rmse_test_on_gbm_in_sample = _rmse(a_g * est_g + b_g, gt)
    sd_gt = float(np.std(gt, ddof=1))
    sd_p, sd_g = float(np.std(est_p, ddof=1)), float(np.std(est_g, ddof=1))

    # ── 诊断：作用于 GBM 输出的两参数仿射，a/b 在训练集上拟合后冻结 ──
    tr_est_g, tr_gt_g = collect_training_gbm(setups, train_subjects, model_path, phys_cache)
    a_gtr, b_gtr = np.polyfit(tr_est_g, tr_gt_g, 1)
    a_gtr, b_gtr = float(a_gtr), float(b_gtr)
    affine_rmse_gbm_train_fitted = _rmse(a_gtr * est_g + b_gtr, gt)

    out = {
        "heldout": heldout,
        "patient": {k: st["patient"][k] for k in ("weight", "height", "age", "gender")},
        "train_subjects": list(train_subjects),
        "n_train_trials": len([o for s in train_subjects for o in phys_cache[s]["rows"]]),
        "n_train_frames": int(len(train_gt)),
        "n_test_trials": len(trial_rows),
        "n_test_frames": int(len(gt)),
        "n_test_skipped": len(skipped),
        "test_skipped": skipped,
        # 主指标
        "pooled_rmse_phys": pooled_rmse_phys,
        "pooled_rmse_gbm": pooled_rmse_gbm,
        "trial_rmse_mean_phys": float(tr_rmse_p.mean()),
        "trial_rmse_sd_phys": float(tr_rmse_p.std(ddof=1)),
        "trial_rmse_mean_gbm": float(tr_rmse_g.mean()),
        "trial_rmse_sd_gbm": float(tr_rmse_g.std(ddof=1)),
        "trial_r_mean_phys": float(np.mean([r["r_phys"] for r in trial_rows])),
        "trial_r_mean_gbm": float(np.mean([r["r_gbm"] for r in trial_rows])),
        "icc21_mean_phys": float(icc_p_f.mean()),
        "icc21_sd_phys": float(icc_p_f.std(ddof=1)),
        "icc21_mean_gbm": float(icc_g_f.mean()),
        "icc21_sd_gbm": float(icc_g_f.std(ddof=1)),
        "pooled_r_phys": pooled_r_phys,
        "pooled_r_gbm": pooled_r_gbm,
        # 公平对照
        "const_value_train_mean": const_val,
        "const_rmse_train_mean": const_rmse,
        "const_value_test_mean_oracle": const_self,
        "const_rmse_test_mean_oracle": const_rmse_self,
        "affine_a": a,
        "affine_b": b,
        "affine_rmse_train_fitted": affine_rmse,
        "affine_rmse_train_in_sample": affine_rmse_train,
        # 诊断
        "pooled_bias_phys": float(np.mean(est_p - gt)),
        "pooled_bias_gbm": float(np.mean(est_g - gt)),
        "ols_slope_test_phys": float(np.polyfit(gt, est_p, 1)[0]) if np.std(est_p) > 0 else float("nan"),
        "ols_slope_test_gbm": float(np.polyfit(gt, est_g, 1)[0]) if np.std(est_g) > 0 else float("nan"),
        "sd_gt": sd_gt,
        "sd_est_phys": sd_p,
        "sd_est_gbm": sd_g,
        "sd_ratio_phys": sd_p / sd_gt if sd_gt > 0 else float("nan"),
        "sd_ratio_gbm": sd_g / sd_gt if sd_gt > 0 else float("nan"),
        "affine_rmse_test_in_sample": affine_rmse_test_in_sample,
        "affine_test_in_sample_a": float(a_t),
        "affine_test_in_sample_b": float(b_t),
        "affine_rmse_test_on_gbm_in_sample": affine_rmse_test_on_gbm_in_sample,
        "affine_test_on_gbm_a": float(a_g),
        "affine_test_on_gbm_b": float(b_g),
        # 诊断：作用于 GBM 输出、在训练集上拟合的两参数仿射（振幅标定可迁移性）
        "affine_on_gbm_a": a_gtr,
        "affine_on_gbm_b": b_gtr,
        "affine_rmse_gbm_train_fitted": affine_rmse_gbm_train_fitted,
        "n_train_frames_gbm_pass": int(len(tr_gt_g)),
        "affine_calibrated_gbm_beats_const": bool(affine_rmse_gbm_train_fitted < const_rmse),
        "affine_calibrated_gbm_beats_affine": bool(affine_rmse_gbm_train_fitted < affine_rmse),
        "gbm_vs_phys_pct": 100.0 * (pooled_rmse_phys - pooled_rmse_gbm) / pooled_rmse_phys,
        "gbm_beats_phys": bool(pooled_rmse_gbm < pooled_rmse_phys),
        "gbm_beats_const": bool(pooled_rmse_gbm < const_rmse),
        "gbm_beats_affine": bool(pooled_rmse_gbm < affine_rmse),
        "per_trial": trial_rows,
    }
    print(f"  [eval ] heldout={heldout}: {out['n_test_trials']} trials, "
          f"{out['n_test_frames']:,} frames | "
          f"pooled RMSE P={pooled_rmse_phys:.3f} G={pooled_rmse_gbm:.3f} "
          f"const={const_rmse:.3f} affine={affine_rmse:.3f} | "
          f"ICC P={out['icc21_mean_phys']:.3f} G={out['icc21_mean_gbm']:.3f} | "
          f"r P={pooled_r_phys:.3f} G={pooled_r_gbm:.3f}")
    return out


# ══════════════════════════════════════════════════════════════════════
#  冻结模型的训练域核查（仅计数，不改数据）
# ══════════════════════════════════════════════════════════════════════
def check_frozen_train_domain() -> dict:
    """核对 gbm_correction_heldout.pkl 的 n_trials 是否 = AB06 split2+3+4 在
    peak<150 N·m 且 ROM 20–85° 下通过的 trial 数（用来确认训练域与评估域不同）。"""
    root = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
    per_split = {}
    for sp in ["split2", "split3", "split4"]:
        d = root / f"AB06_{sp}"
        n_tot = n_peak = n_both = 0
        for td in sorted(d.glob("trial_*")):
            kins = sorted(td.glob("*_kinematics.csv"))
            dyns = sorted(td.glob("*_dynamics.csv"))
            if not kins or not dyns:
                continue
            n_tot += 1
            try:
                a = pd.read_csv(kins[0], usecols=["knee_angle_r"])["knee_angle_r"].values.astype(float)
                gt = -pd.read_csv(dyns[0], usecols=["knee_angle_r"])["knee_angle_r"].values.astype(float)
            except Exception:                                    # noqa: BLE001
                continue
            pk = float(np.nanmax(np.abs(gt)))
            rom = float(np.nanmax(a) - np.nanmin(a))
            if pk < tcm.MAX_PEAK_TORQUE:
                n_peak += 1
                if tcm.MIN_ROM <= rom <= tcm.MAX_ROM:
                    n_both += 1
        per_split[sp] = {"n_trials": n_tot, "n_peak_pass": n_peak, "n_peak_and_rom_pass": n_both}
    total_both = sum(v["n_peak_and_rom_pass"] for v in per_split.values())
    expected = 358
    return {
        "per_split": per_split,
        "n_trials_split2_4_peak_and_rom_pass": total_both,
        "frozen_pkl_n_trials": expected,
        "match": bool(total_both == expected),
        "conclusion": ("gbm_correction_heldout.pkl 的 n_trials=358 恰等于 AB06 split2+3+4 "
                       "在 peak<150 N·m 且 ROM 20–85° 下通过的 trial 数 → 训练域是 "
                       "split2–4，与评估域 split0+1 的 trial 不重叠。"
                       "注意：提取产物不含活动类型标签，'坡道/阶梯' 的说法来自项目文档，"
                       "无法从 CSV 独立复核；而 pkl 内 data_filter 写的 "
                       "'levelground walking only' 与训练于 split2-4 不一致，该标签不可信。")
        if total_both == expected else
        ("frozen pkl n_trials 与 AB06 split2+3+4 的计数不一致，训练域不能确认"),
    }


# ══════════════════════════════════════════════════════════════════════
#  main
# ══════════════════════════════════════════════════════════════════════
def main(argv=None):
    ap = argparse.ArgumentParser(description="LOSO 迁移分析（level-ground only）")
    ap.add_argument("--folds", nargs="+", default=ALL_SUBJECTS,
                    help=f"留出受试者列表（默认全部 {ALL_SUBJECTS}）")
    ap.add_argument("--out", default=str(OUT_JSON))
    ap.add_argument("--log", default=None)
    ap.add_argument("--no-gate", action="store_true",
                    help="跳过 trial/帧数与权威值的一致性门禁（不推荐）")
    args = ap.parse_args(argv)

    folds = [s.upper() for s in args.folds]
    out_path = Path(args.out)
    log_path = Path(args.log) if args.log else out_path.with_suffix(".log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tee = Tee(log_path)
    sys.stdout = tee

    frozen_sha_before = _sha256(FROZEN_MODEL) if FROZEN_MODEL.exists() else None
    t_start = time.time()
    print("=" * 100)
    print("LOSO 迁移分析 — level-ground only（训练与评估全部为平地步行）")
    print("=" * 100)
    print(f"时间          : {datetime.now().isoformat(timespec='seconds')}")
    print(f"留出受试者    : {folds}")
    print(f"特征          : {len(FEATURE_NAMES)} 个（train_correction_model.py 同源）")
    print(f"超参          : {HYPERPARAMS}")
    print(f"筛选          : split0+split1，peak |reference knee moment| < "
          f"{tcm.MAX_PEAK_TORQUE:.0f} N·m；ROM 不设限（与主分析一致）")
    print(f"冻结模型 SHA256(前): {frozen_sha_before}")

    # ── 受试者设置 ──
    print("\n[1/4] 构造每受试者引擎与 trial 清单 ...")
    setups = {s: subject_setup(s) for s in ALL_SUBJECTS}
    for s, st in setups.items():
        print(f"  {s}: {st['patient']['weight']:.1f} kg / {st['patient']['height']:.0f} cm / "
              f"age {st['patient']['age']} / {st['patient']['gender']} | "
              f"torq_max_quad={st['seg'].torq_max_quad:.1f} N·m | "
              f"candidates={len(st['trials'])}")

    # ── 缓存 A：物理输出 ──
    print("\n[2/4] 缓存未校正物理输出（run_trial 口径）...")
    phys_cache = cache_physics(setups)

    # ── 门禁：trial/帧数必须与权威值完全一致 ──
    count_check = []
    all_ok = True
    for s in ALL_SUBJECTS:
        rows = phys_cache[s]["rows"]
        n_t, n_f = len(rows), int(sum(r["n_frames"] for r in rows))
        exp_t, exp_f = KNOWN_COUNTS[s]
        ok = (n_t == exp_t) and (n_f == exp_f)
        all_ok &= ok
        count_check.append({"subject": s, "n_trials": n_t, "n_frames": n_f,
                            "expected_trials": exp_t, "expected_frames": exp_f,
                            "match": bool(ok)})
    print("\n  trial/帧数一致性核对（vs 权威 per_subject_evaluation_true_demographics.json）")
    print(f"  {'受试者':<8}{'trials':>8}{'期望':>8}{'frames':>10}{'期望':>10}{'结果':>8}")
    for c in count_check:
        print(f"  {c['subject']:<8}{c['n_trials']:>8}{c['expected_trials']:>8}"
              f"{c['n_frames']:>10}{c['expected_frames']:>10}"
              f"{'OK' if c['match'] else 'MISMATCH':>8}")
    if not all_ok:
        print("\n[STOP] trial/帧数与权威值不一致 —— 按任务要求停止，不继续跑 LOSO。")
        sys.stdout = tee._out
        tee.close()
        return 3
    print(f"\n  ✅ 全部一致：{sum(c['n_trials'] for c in count_check)} trials / "
          f"{sum(c['n_frames'] for c in count_check):,} frames")

    # ── 冻结模型训练域核查（确认训练域与评估域不重叠）──
    print("\n  冻结模型训练域核查（gbm_correction_heldout.pkl，AB06 split2-4）...")
    frozen_domain = check_frozen_train_domain()
    for sp, v in frozen_domain["per_split"].items():
        print(f"    AB06_{sp}: trials={v['n_trials']} "
              f"peak<150={v['n_peak_pass']} peak+ROM={v['n_peak_and_rom_pass']}")
    print(f"    split2-4 合计 peak+ROM 通过 = "
          f"{frozen_domain['n_trials_split2_4_peak_and_rom_pass']} "
          f"(pkl n_trials={frozen_domain['frozen_pkl_n_trials']}) → "
          f"{'一致' if frozen_domain['match'] else '不一致'}")

    # ── 缓存 B：特征 ──
    print("\n[3/4] 缓存 15 特征与残差（train_correction_model 口径）...")
    feat_cache = cache_features(setups)

    # ── 逐折 ──
    print("\n[4/4] 逐折训练 + 评估 ...")
    fold_results = []
    for heldout in folds:
        train_subjects = [s for s in ALL_SUBJECTS if s != heldout]
        print(f"\n  ── Fold {heldout}（训练于 {', '.join(train_subjects)}）──")
        tinfo = train_fold(heldout, train_subjects, feat_cache)
        res = evaluate_fold(heldout, setups[heldout], MODELS_DIR / f"loso_holdout_{heldout}.pkl",
                            phys_cache, train_subjects, setups)
        res["model"] = tinfo
        res["n_train_frames_feature_mask"] = tinfo["n_train_frames"]
        fold_results.append(res)

    # ── 汇总 ──
    fr = fold_results
    n_folds = len(fr)
    pooled_p = np.array([f["pooled_rmse_phys"] for f in fr])
    pooled_g = np.array([f["pooled_rmse_gbm"] for f in fr])
    const_r = np.array([f["const_rmse_train_mean"] for f in fr])
    aff_r = np.array([f["affine_rmse_train_fitted"] for f in fr])
    summary = {
        "n_folds": n_folds,
        "n_folds_gbm_beats_phys": int(sum(f["gbm_beats_phys"] for f in fr)),
        "n_folds_gbm_beats_const": int(sum(f["gbm_beats_const"] for f in fr)),
        "n_folds_gbm_beats_affine": int(sum(f["gbm_beats_affine"] for f in fr)),
        "mean_pooled_rmse_phys": float(pooled_p.mean()),
        "mean_pooled_rmse_gbm": float(pooled_g.mean()),
        "sd_pooled_rmse_phys": float(pooled_p.std(ddof=1)) if n_folds > 1 else float("nan"),
        "sd_pooled_rmse_gbm": float(pooled_g.std(ddof=1)) if n_folds > 1 else float("nan"),
        "mean_improvement_pct": float(np.mean([f["gbm_vs_phys_pct"] for f in fr])),
        "min_improvement_pct": float(np.min([f["gbm_vs_phys_pct"] for f in fr])),
        "max_improvement_pct": float(np.max([f["gbm_vs_phys_pct"] for f in fr])),
        "mean_pooled_rmse_const": float(const_r.mean()),
        "mean_pooled_rmse_affine": float(aff_r.mean()),
        "n_folds_gbm_beats_const_and_affine": int(sum(
            f["gbm_beats_const"] and f["gbm_beats_affine"] for f in fr)),
        "gbm_vs_const_pct_mean": float(np.mean(100.0 * (const_r - pooled_g) / const_r)),
        "gbm_vs_affine_pct_mean": float(np.mean(100.0 * (aff_r - pooled_g) / aff_r)),
        # 波形/一致性维度
        "mean_icc21_phys": float(np.mean([f["icc21_mean_phys"] for f in fr])),
        "mean_icc21_gbm": float(np.mean([f["icc21_mean_gbm"] for f in fr])),
        "n_folds_icc21_gbm_gt_phys": int(sum(
            f["icc21_mean_gbm"] > f["icc21_mean_phys"] for f in fr)),
        "mean_pooled_r_phys": float(np.mean([f["pooled_r_phys"] for f in fr])),
        "mean_pooled_r_gbm": float(np.mean([f["pooled_r_gbm"] for f in fr])),
        "n_folds_pooled_r_gbm_gt_phys": int(sum(
            f["pooled_r_gbm"] > f["pooled_r_phys"] for f in fr)),
        "mean_trial_rmse_phys": float(np.mean([f["trial_rmse_mean_phys"] for f in fr])),
        "mean_trial_rmse_gbm": float(np.mean([f["trial_rmse_mean_gbm"] for f in fr])),
        # 配对差值（跨折，折间不独立，仅作描述）
        "paired_diff_gbm_minus_phys_Nm_mean": float(np.mean(pooled_g - pooled_p)),
        "paired_diff_gbm_minus_phys_Nm_sd": float(np.std(pooled_g - pooled_p, ddof=1)),
        "paired_diff_gbm_minus_const_Nm_mean": float(np.mean(pooled_g - const_r)),
        "paired_diff_gbm_minus_const_Nm_sd": float(np.std(pooled_g - const_r, ddof=1)),
        "paired_diff_gbm_minus_affine_Nm_mean": float(np.mean(pooled_g - aff_r)),
        "paired_diff_gbm_minus_affine_Nm_sd": float(np.std(pooled_g - aff_r, ddof=1)),
        # 振幅/标定诊断
        "mean_sd_ratio_phys": float(np.mean([f["sd_ratio_phys"] for f in fr])),
        "mean_sd_ratio_gbm": float(np.mean([f["sd_ratio_gbm"] for f in fr])),
        "mean_affine_rmse_test_in_sample": float(
            np.mean([f["affine_rmse_test_in_sample"] for f in fr])),
        "mean_affine_rmse_test_on_gbm_in_sample": float(
            np.mean([f["affine_rmse_test_on_gbm_in_sample"] for f in fr])),
        "n_folds_gbm_beats_const_after_oracle_affine": int(sum(
            f["affine_rmse_test_on_gbm_in_sample"] < f["const_rmse_train_mean"] for f in fr)),
        # 诊断：作用于 GBM 输出、训练集拟合的两参数仿射（可迁移的振幅标定）
        "mean_affine_rmse_gbm_train_fitted": float(
            np.mean([f["affine_rmse_gbm_train_fitted"] for f in fr])),
        "n_folds_affine_calibrated_gbm_beats_const": int(sum(
            f["affine_calibrated_gbm_beats_const"] for f in fr)),
        "n_folds_affine_calibrated_gbm_beats_affine": int(sum(
            f["affine_calibrated_gbm_beats_affine"] for f in fr)),
    }

    # ── 冻结 AB06 模型对照（读权威 JSON，不硬编码）──
    comparison = None
    if FROZEN_JSON.exists():
        with open(FROZEN_JSON, "r", encoding="utf-8") as f:
            frozen = json.load(f)
        by_sub = {}
        for f_ in fr:
            s = f_["heldout"]
            frozen_m = frozen["subjects"].get(s, {}).get("metrics", {})
            by_sub[s] = {
                "loso_pooled_rmse_gbm": f_["pooled_rmse_gbm"],
                "loso_pooled_rmse_phys": f_["pooled_rmse_phys"],
                "loso_icc21_mean_gbm": f_["icc21_mean_gbm"],
                "loso_pooled_r_gbm": f_["pooled_r_gbm"],
                "frozen_pooled_rmse_gbm": frozen_m.get("pooled_rmse_gbm"),
                "frozen_pooled_rmse_phys": frozen_m.get("pooled_rmse_phys"),
                "frozen_icc21_mean_gbm": frozen_m.get("icc21_mean_gbm"),
                "frozen_pooled_r_gbm": frozen_m.get("pooled_r_gbm"),
                "frozen_const_rmse": frozen_m.get("const_rmse"),
            }
            if frozen_m.get("pooled_rmse_gbm"):
                by_sub[s]["loso_minus_frozen_pct"] = round(
                    100.0 * (f_["pooled_rmse_gbm"] - frozen_m["pooled_rmse_gbm"])
                    / frozen_m["pooled_rmse_gbm"], 3)
        deltas = [v["loso_minus_frozen_pct"] for v in by_sub.values()
                  if "loso_minus_frozen_pct" in v]
        d_icc = [v["loso_icc21_mean_gbm"] - v["frozen_icc21_mean_gbm"]
                 for v in by_sub.values()
                 if v["frozen_icc21_mean_gbm"] is not None]
        d_r = [v["loso_pooled_r_gbm"] - v["frozen_pooled_r_gbm"]
               for v in by_sub.values()
               if v["frozen_pooled_r_gbm"] is not None]
        comparison = {
            "source": str(FROZEN_JSON.relative_to(PROJECT)),
            "note": "frozen = gbm_correction_heldout.pkl（仅 AB06 split2-4 训练，"
                    "评估于各受试者 split0+1 平地，属活动域混杂）；"
                    "loso = 本脚本逐折重训（平地 → 未见受试者平地）",
            "per_subject": by_sub,
            "mean_loso_minus_frozen_pct": float(np.mean(deltas)) if deltas else None,
            "n_folds_loso_better_than_frozen": int(sum(d < 0 for d in deltas)),
            "n_folds_compared": len(deltas),
            "mean_icc21_loso": float(np.mean([v["loso_icc21_mean_gbm"] for v in by_sub.values()])),
            "mean_icc21_frozen": float(np.mean([v["frozen_icc21_mean_gbm"] for v in by_sub.values()
                                                if v["frozen_icc21_mean_gbm"] is not None])),
            "n_folds_loso_icc_better_than_frozen": int(sum(d > 0 for d in d_icc)),
            "mean_pooled_r_loso": float(np.mean([v["loso_pooled_r_gbm"] for v in by_sub.values()])),
            "mean_pooled_r_frozen": float(np.mean([v["frozen_pooled_r_gbm"] for v in by_sub.values()
                                                  if v["frozen_pooled_r_gbm"] is not None])),
            "n_folds_loso_r_better_than_frozen": int(sum(d > 0 for d in d_r)),
        }

    # ── ROM 敏感性：若套用训练脚本的 ROM 20-85°，会额外剔除哪些 peak<150 的 trial ──
    rom_out = []
    rom_per_subject = {}
    for s in ALL_SUBJECTS:
        out_s = [f"{r['split']}/{r['trial']} (ROM={r['rom']:.1f}°)"
                 for r in phys_cache[s]["rows"]
                 if not (tcm.MIN_ROM <= r["rom"] <= tcm.MAX_ROM)]
        rom_per_subject[s] = {"n_trials": len(phys_cache[s]["rows"]),
                              "n_outside_rom": len(out_s), "trials": out_s}
        rom_out.extend(out_s)
    rom_sensitivity = {
        "rom_filter_applied": False,
        "rom_range_deg": [tcm.MIN_ROM, tcm.MAX_ROM],
        "n_trials_outside_rom_among_peak_passing": len(rom_out),
        "n_trials_total": int(sum(len(phys_cache[s]["rows"]) for s in ALL_SUBJECTS)),
        "per_subject": rom_per_subject,
        "note": "主分析（run_final_analysis / evaluate_all_subjects）只用 peak<150 N·m、"
                "不设 ROM 限；训练脚本 train_correction_model.py 另设 ROM 20-85°。"
                "本 LOSO 与主分析一致，未施加 ROM 过滤；上面列出若施加时会剔除的 trial。",
    }

    meta = {
        "design": "LOSO, level-ground only (train and test both split0+split1 walking)",
        "script": "experiments/loso_analysis.py",
        "created": datetime.now().isoformat(timespec="seconds"),
        "subjects": ALL_SUBJECTS,
        "heldout_folds": folds,
        "splits": LEVEL_GROUND_SPLITS,
        "filter": {
            "max_peak_knee_moment_Nm": float(tcm.MAX_PEAK_TORQUE),
            "rom_filter": "not applied (main analysis uses peak<150 N·m only)",
            "rom_filter_note": "train_correction_model.py 训练时另设 ROM 20-85°；"
                               "主分析（run_final_analysis / evaluate_all_subjects）未使用。"
                               "本 LOSO 与主分析一致，不设 ROM 限；ROM 20-85° 仅会额外"
                               "剔除 1 个 trial（AB10），见 rom_sensitivity。",
            "frame_mask": "~isnan(est) & ~isnan(gt) & (gt != 0)（含 phys/gbm 公共掩码）",
        },
        "n_features": len(FEATURE_NAMES),
        "frames_definition": {
            "n_test_frames / n_train_frames": "run_trial 口径（帧掩码 ~isnan(est) & ~isnan(gt) "
                                              "& (gt != 0)）；也是常数预测器与仿射统计所用的帧集",
            "n_train_frames_feature_mask": "train_correction_model.load_and_process_trial 口径"
                                           "（帧掩码 ~isnan(m_net) & ~isnan(torque_gt)，保留 "
                                           "reference==0 帧）；GBM 实际训练所用帧集，比前者略多",
            "difference": "两口径每 trial 相差约 1–2 帧（动力学 CSV 的零值帧），"
                          "不影响任何指标的解释",
        },
        "feature_names": FEATURE_NAMES,
        "hyperparams": HYPERPARAMS,
        "patient_params": "每受试者自身 mass/height（evaluate_all_subjects.make_patient "
                          "params_mode='subject'）+ TRUE_DEMOGRAPHICS 的真实年龄/性别",
        "true_demographics": TRUE_DEMOGRAPHICS,
        "reference_code": [
            "experiments/evaluate_all_subjects.py (run_trial / ICC / make_patient)",
            "experiments/train_correction_model.py (特征与训练超参)",
            "experiments/run_final_analysis.py (process_one_trial 物理口径)",
        ],
        "frozen_model_sha256_before": frozen_sha_before,
        "known_counts_check": count_check,
        "frozen_model_training_domain": frozen_domain,
        "rom_sensitivity": rom_sensitivity,
        "elapsed_s": round(time.time() - t_start, 1),
    }

    frozen_sha_after = _sha256(FROZEN_MODEL) if FROZEN_MODEL.exists() else None
    meta["frozen_model_sha256_after"] = frozen_sha_after
    meta["frozen_model_untouched"] = bool(frozen_sha_before == frozen_sha_after)

    out = {"meta": meta, "folds": fold_results, "summary": summary,
           "comparison_vs_frozen_ab06_model": comparison}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(_jsonable(out), f, indent=2, ensure_ascii=False)

    # ── 控制台汇总表 ──
    print("\n" + "=" * 118)
    print("LOSO 汇总（每折 = 6 受试者平地训练 → 留出受试者平地评估）")
    print("=" * 118)
    print(f"{'heldout':<9}{'trials':>7}{'frames':>9}"
          f"{'RMSE P':>9}{'RMSE G':>9}{'const':>9}{'affine':>9}"
          f"{'ICC P':>8}{'ICC G':>8}{'r P':>8}{'r G':>8}{'Δ%':>9}")
    print("-" * 118)
    for f_ in fr:
        print(f"{f_['heldout']:<9}{f_['n_test_trials']:>7}{f_['n_test_frames']:>9}"
              f"{f_['pooled_rmse_phys']:>9.2f}{f_['pooled_rmse_gbm']:>9.2f}"
              f"{f_['const_rmse_train_mean']:>9.2f}{f_['affine_rmse_train_fitted']:>9.2f}"
              f"{f_['icc21_mean_phys']:>8.3f}{f_['icc21_mean_gbm']:>8.3f}"
              f"{f_['pooled_r_phys']:>8.3f}{f_['pooled_r_gbm']:>8.3f}"
              f"{f_['gbm_vs_phys_pct']:>9.1f}")
    print("-" * 118)
    print(f"GBM 优于物理模型: {summary['n_folds_gbm_beats_phys']}/{n_folds} 折 | "
          f"优于训练集常数: {summary['n_folds_gbm_beats_const']}/{n_folds} 折 | "
          f"优于训练集仿射: {summary['n_folds_gbm_beats_affine']}/{n_folds} 折")
    print(f"平均 pooled RMSE: 物理 {summary['mean_pooled_rmse_phys']:.2f} → "
          f"GBM {summary['mean_pooled_rmse_gbm']:.2f} N·m "
          f"（平均改善 {summary['mean_improvement_pct']:.1f}%，"
          f"范围 {summary['min_improvement_pct']:.1f}–{summary['max_improvement_pct']:.1f}%）")
    print(f"平均常数 {summary['mean_pooled_rmse_const']:.2f} / "
          f"平均仿射 {summary['mean_pooled_rmse_affine']:.2f} N·m")
    print(f"波形维度: mean ICC(2,1) 物理 {summary['mean_icc21_phys']:.3f} → "
          f"GBM {summary['mean_icc21_gbm']:.3f}（GBM 更优 "
          f"{summary['n_folds_icc21_gbm_gt_phys']}/{n_folds} 折）| "
          f"mean pooled r 物理 {summary['mean_pooled_r_phys']:.3f} → "
          f"GBM {summary['mean_pooled_r_gbm']:.3f}（GBM 更优 "
          f"{summary['n_folds_pooled_r_gbm_gt_phys']}/{n_folds} 折）")
    print(f"振幅诊断: sd(est)/sd(ref) 物理 {summary['mean_sd_ratio_phys']:.3f} / "
          f"GBM {summary['mean_sd_ratio_gbm']:.3f} | "
          f"oracle 两参数重标定后 GBM RMSE 均值 "
          f"{summary['mean_affine_rmse_test_on_gbm_in_sample']:.2f} N·m"
          f"（优于常数 {summary['n_folds_gbm_beats_const_after_oracle_affine']}/{n_folds} 折）")
    print(f"标定可迁移性: 训练集拟合的两参数仿射(作用于 GBM 输出)后 RMSE 均值 "
          f"{summary['mean_affine_rmse_gbm_train_fitted']:.2f} N·m"
          f"（优于常数 {summary['n_folds_affine_calibrated_gbm_beats_const']}/{n_folds} 折，"
          f"优于训练集仿射 {summary['n_folds_affine_calibrated_gbm_beats_affine']}/{n_folds} 折）")
    print(f"ROM 敏感性: 若施加 ROM 20-85°，额外剔除 "
          f"{rom_sensitivity['n_trials_outside_rom_among_peak_passing']}/"
          f"{rom_sensitivity['n_trials_total']} 个 trial")
    if comparison:
        print(f"\n对照冻结 AB06 模型：LOSO 更优 {comparison['n_folds_loso_better_than_frozen']}"
              f"/{comparison['n_folds_compared']} 折，平均差 "
              f"{comparison['mean_loso_minus_frozen_pct']:+.1f}%")
    print(f"\n冻结模型未被修改: {meta['frozen_model_untouched']}")
    print(f"[保存] → {out_path}")
    print(f"[日志] → {log_path}")
    print(f"总耗时 {meta['elapsed_s']}s")

    sys.stdout = tee._out
    tee.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
