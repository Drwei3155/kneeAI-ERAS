#!/usr/bin/env python3
"""
recompute_training_domain_metrics.py — 复算论文的训练域 / 验证子集 / 留出集指标
==============================================================================
论文 main.tex:156 的原句:
  "On the training splits (walking-compatible trials from splits 2--4, 358 trials,
   156,592 frames, with a held-out 10% validation subset) it achieved r = 0.926 with
   RMSE = 18.52 N·m (r = 0.922, RMSE = 18.97 N·m on the validation subset). On the
   strictly held-out evaluation splits it achieved r = 0.226 with RMSE = 26.78 N·m.
   The amplitude correlation therefore fell by a factor of 4.1 outside the training
   domain ..."

本脚本用**与论文一致的口径**重跑 experiments/train_correction_model.py 的数据构建与
训练流程 (AB06 splits 2-4, peak<150 N·m, ROM 20-85°, 10% 验证子集, random_state=42,
HistGradientBoosting 同超参), 并:

  1. 落盘训练规模 (trials / frames) —— 核对论文的 358 / 156,592;
  2. 落盘训练域与验证子集的 r / RMSE;
  3. 从引擎缓存复算留出集 (AB06 split0+1) 的 r / RMSE, 并注明其口径
     (0.226 是**逐 trial Pearson r 的均值**, 26.78 是**逐 trial RMSE 的均值**,
      24.533 是 pooled 帧级 RMSE);
  4. 给出 4.1 倍的计算式, 并同时给出**同口径**的替代比值
     (论文的 0.926 与 0.226 是两个不同统计量, 不能直接相除而不加说明);
  5. 附带检验: 22.85 N·m 是否来自本脚本这条「原始特征」训练路径的置换重要性
     (作为 22.85 溯源的一个可证伪假设)。

不覆盖 core/models/gbm_correction_heldout.pkl: 本脚本只读该模型, 重训模型写到
experiments/results/_tmp_retrain/ 下。

输出: experiments/results/training_domain_metrics.json
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402
from experiments.train_correction_model import (  # noqa: E402
    collect_trial_dirs, load_and_process_trial,
)

DATA_ROOT = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
TRAIN_SPLITS = ["AB06_split2", "AB06_split3", "AB06_split4"]
EVAL_SPLITS = ["AB06_split0", "AB06_split1"]
OUT_JSON = PROJECT / "experiments" / "results" / "training_domain_metrics.json"
CACHE_X = PROJECT / "experiments" / "results" / "_tmp_retrain" / "train_domain_raw_features.npz"
ENGINE_CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"
PUBLISHED_MODEL = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
RETRAIN_PKL = PROJECT / "experiments" / "results" / "_tmp_retrain" / "gbm_correction_retrain_splits234.pkl"
FINAL_JSON = PROJECT / "experiments" / "results" / "final_analysis.json"

PATIENT = {"weight": 74.8, "height": 180.0, "age": 28,
           "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}
FEATURE_NAMES_RAW = ["angle", "sin(angle)", "cos(angle)", "omega", "|omega|",
                     "omega*sign(omega)", "alpha", "hip_angle", "ankle_angle",
                     "angle*omega/100", "M_net", "GRF/100", "omega_direction",
                     "sin(2*angle)", "vel_pos"]
PHYSICS_IDX = [10, 11]

SEED = 42


def log(m=""):
    print(m, flush=True)


def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def build_or_load_train_domain():
    if CACHE_X.exists():
        z = np.load(CACHE_X, allow_pickle=True)
        log(f"  载入缓存特征 {CACHE_X.name}")
        return z["X"], z["y"], z["seg"], [str(s) for s in z["trials"]]

    roots = [str(DATA_ROOT / sp) for sp in TRAIN_SPLITS]
    trial_dirs = collect_trial_dirs(roots, skip_treadmill=True)  # 与脚本默认一致
    log(f"  待处理 trial 目录: {len(trial_dirs)}")
    seg = BodySegmentParams(PATIENT)
    engine = BiomechEngine(seg, position="站立")
    feats, resid, seglens, names = [], [], [], []
    for td in trial_dirs:
        r = load_and_process_trial(td, engine, PATIENT)
        if r is None:
            continue
        feats.append(r["features"])
        resid.append(r["residual"])
        seglens.append(r["n"])
        names.append(f"{td.parent.name}/{td.name}")
    X = np.vstack(feats)
    y = np.concatenate(resid)
    seg = np.array(seglens, dtype=int)
    CACHE_X.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CACHE_X, X=X, y=y, seg=seg, trials=np.array(names))
    log(f"  特征已缓存: {CACHE_X.name}")
    return X, y, seg, names


def per_trial_r(est, gt, seglens):
    out, off = [], 0
    for n in seglens:
        e = est[off:off + n]
        g = gt[off:off + n]
        if len(e) >= 20 and np.std(e) > 0 and np.std(g) > 0:
            out.append(stats.pearsonr(e, g)[0])
        off += n
    return np.array(out)


def heldout_metrics_from_engine_cache():
    """留出集 (AB06 split0+1, 97 trials) 指标: 直接由引擎自身校正输出复算。"""
    z = np.load(ENGINE_CACHE, allow_pickle=True)
    keep, GT, MC, Mraw = z["keep_ev"], z["GT_ev"], z["Mcorr_ev"], z["Mraw_ev"]
    seg_ev = z["seg_ev"]
    m = keep & (GT != 0)
    pooled = rmse(MC[m], GT[m])
    r_pooled = float(stats.pearsonr(MC[m], GT[m])[0])
    trial_rmse, trial_r = [], []
    off = 0
    for n in seg_ev:
        sl = slice(off, off + n)
        mm = keep[sl] & (GT[sl] != 0)
        if int(mm.sum()) >= 20:
            trial_rmse.append(rmse(MC[sl][mm], GT[sl][mm]))
            if np.std(MC[sl][mm]) > 0:
                trial_r.append(stats.pearsonr(MC[sl][mm], GT[sl][mm])[0])
        off += n
    trial_rmse = np.array(trial_rmse)
    trial_r = np.array(trial_r)
    uncorr = rmse(Mraw[m], GT[m])
    return {
        "n_trials": int(len(seg_ev)),
        "n_frames_used": int(m.sum()),
        "pooled_rmse": pooled,
        "pooled_r_est_gt": r_pooled,
        "trial_rmse_mean": float(trial_rmse.mean()),
        "trial_rmse_sd": float(trial_rmse.std(ddof=1)),
        "trial_rmse_n": int(trial_rmse.size),
        "mean_per_trial_r": float(trial_r.mean()),
        "sd_per_trial_r": float(trial_r.std(ddof=1)),
        "uncorrected_pooled_rmse": uncorr,
    }


def main():
    t0 = time.time()
    log("=" * 78)
    log("训练域 / 验证子集 / 留出集 指标复算")
    log("=" * 78)

    log("\n[1/5] 构建训练域特征 (AB06 splits 2-4, 与 train_correction_model.py 同路径) ...")
    X, y, seg, trial_names = build_or_load_train_domain()
    n_trials, n_frames = len(seg), X.shape[0]
    log(f"  trials = {n_trials};  frames = {n_frames:,}")
    log(f"  论文声称: trials = 358;  frames = 156,592")
    log(f"  一致: trials {n_trials == 358}, frames {n_frames == 156592}")

    log("\n[2/5] 90/10 划分 + 同超参重训 ...")
    X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.10, random_state=SEED)
    model = HistGradientBoostingRegressor(
        max_iter=200, max_depth=6, learning_rate=0.05, min_samples_leaf=5,
        l2_regularization=0.1, early_stopping=True, validation_fraction=0.1,
        n_iter_no_change=15, random_state=SEED, verbose=0,
    )
    model.fit(X_tr, y_tr)
    log(f"  n_iter = {model.n_iter_}; fit {X_tr.shape[0]:,} / val {X_val.shape[0]:,}")

    pred_all = model.predict(X)
    pred_val = model.predict(X_val)
    train_r = float(stats.pearsonr(pred_all, y)[0])
    train_rmse = rmse(pred_all, y)
    val_r = float(stats.pearsonr(pred_val, y_val)[0])
    val_rmse = rmse(pred_val, y_val)
    log(f"  训练域 (全 156,592 帧): r = {train_r:.6f}, RMSE = {train_rmse:.4f}")
    log(f"  验证子集 (15,660 帧):  r = {val_r:.6f}, RMSE = {val_rmse:.4f}")

    # 与脚本自身落盘的元数据交叉核对
    meta = pickle.load(open(RETRAIN_PKL, "rb"))
    log(f"  train_correction_model.py 自身输出: "
        f"r={meta['training_r']:.6f}/{meta['training_rmse']:.4f}, "
        f"val r={meta['validation_r']:.6f}/{meta['validation_rmse']:.4f}")

    log("\n[3/5] 训练域的同口径统计量 (est vs GT, 与留出集口径可比) ...")
    m_net = X[:, 10]
    gt_all = m_net + y
    est_all = m_net + pred_all
    pooled_r_train = float(stats.pearsonr(est_all, gt_all)[0])
    per_trial_r_train = per_trial_r(est_all, gt_all, seg)
    log(f"  pooled r(est,GT) = {pooled_r_train:.4f}")
    log(f"  mean per-trial r(est,GT) = {per_trial_r_train.mean():.4f} "
        f"± {per_trial_r_train.std(ddof=1):.4f} (n={per_trial_r_train.size})")

    log("\n[4/5] 留出集 (AB06 split0+1) 复算 ...")
    held = heldout_metrics_from_engine_cache()
    for k, v in held.items():
        log(f"  {k}: {v}")

    log("\n[5/5] 22.85 溯源假设检验: 本路径 (原始特征) 的置换重要性 ...")
    imp = permutation_importance(model, X_val, y_val, n_repeats=10,
                                 random_state=SEED, n_jobs=1,
                                 scoring="neg_root_mean_squared_error")
    imp_rows = []
    for i, nm in enumerate(FEATURE_NAMES_RAW):
        d = -imp.importances[i]
        imp_rows.append({"feature": nm, "index": i, "is_physics": i in PHYSICS_IDX,
                         "dRMSE_mean": float(d.mean()), "dRMSE_sd": float(d.std())})
    kin_sum_raw = float(sum(r["dRMSE_mean"] for r in imp_rows if not r["is_physics"]))
    mnet_raw = next(r["dRMSE_mean"] for r in imp_rows if r["feature"] == "M_net")
    log(f"  原始特征路径: M_net = {mnet_raw:.4f}; 13 运动学之和 = {kin_sum_raw:.4f}")
    log(f"  (若 22.85 来自这条路径, 此处应接近 22.85)")

    # ── 4.1 倍 ──
    r_train_round = round(train_r, 3)
    r_held_paper = 0.226
    ratio_paper = r_train_round / r_held_paper
    ratio_exact = train_r / held["mean_per_trial_r"]
    ratio_pooled = train_r / held["pooled_r_est_gt"]

    result = {
        "meta": {
            "purpose": ("Recompute the training-domain / validation-subset / held-out metrics quoted in "
                        "main.tex:156 and document how the 'factor of 4.1' is obtained."),
            "script": "experiments/recompute_training_domain_metrics.py",
            "training_code_path": "experiments/train_correction_model.py (load_and_process_trial)",
            "train_splits": TRAIN_SPLITS,
            "eval_splits": EVAL_SPLITS,
            "split_rule": ("train_test_split(X, y, test_size=0.10, random_state=42); the 10% subset is a "
                           "random FRAME subset, not a trial-level split"),
            "model": ("HistGradientBoostingRegressor(max_iter=200, max_depth=6, learning_rate=0.05, "
                      "min_samples_leaf=5, l2_regularization=0.1, early_stopping=True, "
                      "validation_fraction=0.1, n_iter_no_change=15, random_state=42)"),
            "filters": {"max_peak_torque_Nm": 150, "rom_deg": [20, 85],
                        "activity": "level-ground walking (treadmill/ramp excluded by path keyword; "
                                    "AB06 trial dirs carry no activity label, see report)"},
            "published_model_untouched": str(PUBLISHED_MODEL.relative_to(PROJECT)),
            "retrained_model_path": str(RETRAIN_PKL.relative_to(PROJECT)),
        },
        "training_scale": {
            "n_trials": n_trials,
            "n_frames": n_frames,
            "paper_n_trials": 358,
            "paper_n_frames": 156592,
            "trials_match": bool(n_trials == 358),
            "frames_match": bool(n_frames == 156592),
            "n_validation_frames": int(X_val.shape[0]),
            "n_fit_frames": int(X_tr.shape[0]),
        },
        "training_domain": {
            "r": train_r,
            "rmse": train_rmse,
            "definition": "pooled Pearson r and RMSE between predicted residual and true residual, over all 156,592 frames",
            "paper_r": 0.926,
            "paper_rmse": 18.52,
            "matches": bool(abs(train_r - 0.926) < 1e-3 and abs(train_rmse - 18.52) < 0.005),
            "reproduced_by_training_script": {
                "training_r": float(meta["training_r"]),
                "training_rmse": float(meta["training_rmse"]),
            },
        },
        "validation_subset": {
            "r": val_r,
            "rmse": val_rmse,
            "definition": "same statistics on the held-out 10% random frame subset (15,660 frames)",
            "paper_r": 0.922,
            "paper_rmse": 18.97,
            "matches": bool(abs(val_r - 0.922) < 1e-3 and abs(val_rmse - 18.97) < 0.005),
            "reproduced_by_training_script": {
                "validation_r": float(meta["validation_r"]),
                "validation_rmse": float(meta["validation_rmse"]),
            },
        },
        "heldout_domain": {
            **held,
            "source": ("recomputed from experiments/results/_engine_feature_cache.npz "
                       "(engine-corrected output of gbm_correction_heldout.pkl)"),
            "paper_values": {"mean_per_trial_r": 0.226, "trial_rmse_mean": 26.78,
                             "pooled_rmse": 24.533},
            "note": ("the paper's r = 0.226 is the MEAN OF PER-TRIAL Pearson r, and 26.78 is the MEAN "
                     "OF PER-TRIAL RMSE; neither is the pooled frame-level statistic (pooled r = 0.1358, "
                     "pooled RMSE = 24.533). The training-domain r = 0.926 is a pooled frame-level "
                     "correlation of residual predictions."),
        },
        "amplitude_correlation_ratio_4_1": {
            "paper_expression": "0.926 / 0.226",
            "value_from_paper_numbers": ratio_paper,
            "value_from_recomputed_numbers": ratio_exact,
            "rounded": round(ratio_exact, 1),
            "matches_paper": bool(round(ratio_exact, 1) == 4.1 or round(ratio_paper, 1) == 4.1),
            "caveat": ("the numerator and denominator are NOT the same statistic: 0.926 is a pooled "
                       "frame-level correlation between predicted and true RESIDUAL, whereas 0.226 is the "
                       "mean of per-trial correlations between estimated and reference MOMENT. The ratio is "
                       "arithmetically correct for those two numbers but compares different quantities."),
            "like_for_like_alternatives": {
                "pooled_r_train_over_pooled_r_heldout": ratio_pooled,
                "residual_r_train_over_residual_r_heldout": train_r / 0.8347279070653253,
                "mean_per_trial_r_train_over_mean_per_trial_r_heldout":
                    float(per_trial_r_train.mean() / held["mean_per_trial_r"]),
                "note": ("residual r on the held-out domain (0.8347) is taken from "
                         "experiments/results/ablation_engine_features.json "
                         "(published_model.r_corr_resid)"),
            },
        },
        "training_domain_like_for_like": {
            "pooled_r_est_gt": pooled_r_train,
            "mean_per_trial_r_est_gt": float(per_trial_r_train.mean()),
            "sd_per_trial_r_est_gt": float(per_trial_r_train.std(ddof=1)),
            "n_trials": int(per_trial_r_train.size),
            "note": ("computed with est = M_net + predicted residual and GT = M_net + true residual, "
                     "i.e. on the same footing as the held-out per-trial statistics"),
        },
        "provenance_test_22_85_raw_feature_path": {
            "hypothesis": ("22.85 N·m was computed on the OLDER (raw-feature) training path rather than on "
                           "the engine-feature path that produced 36.91 / 5.15"),
            "model_M_net_dRMSE": mnet_raw,
            "sum_13_kinematic_dRMSE": kin_sum_raw,
            "matches_22_85": bool(abs(kin_sum_raw - 22.85) < 0.05),
            "per_feature": sorted(imp_rows, key=lambda r: -r["dRMSE_mean"]),
        },
        "elapsed_s": time.time() - t0,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n总耗时 {time.time()-t0:.0f}s -> {OUT_JSON}")


if __name__ == "__main__":
    main()
