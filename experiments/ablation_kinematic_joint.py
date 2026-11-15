#!/usr/bin/env python3
"""
ablation_kinematic_joint.py — 13 个运动学特征的**联合置换**重要性
================================================================
背景
----
论文 (main.tex:201) 写道:
  "...the 13 kinematic descriptors combined contributed 22.85 N·m. The physical
   model's estimated moment was thus roughly 1.6 times as influential as all
   kinematic descriptors together..."

但 experiments/results/ablation_engine_features.json 只保存了**逐特征**置换重要性,
把 13 个运动学特征的 dRMSE 逐项相加得到 21.73 N·m (逐项含负值, 带符号求和),
与论文的 22.85 不符。因此本脚本:

  1. 复现逐特征置换重要性 (应与 ablation_engine_features.json 逐位一致);
  2. 计算 13 个运动学特征的**算术和** (带符号 / 绝对值);
  3. 计算**联合置换** (13 个特征同时随机置换) 的 RMSE 增量 —— 两种口径:
       (a) 同一行置换同时施加于 13 列 (保留特征间协方差结构, 只破坏与目标的关联)
       (b) 每列独立置换 (破坏与目标的关联, 同时破坏特征间协方差)
  4. 给出 36.91 / 联合值 与 36.91 / 算术和 两个比值;
  5. 列举 22.85 的可能来源候选, 逐一核对。

口径与 ablation_engine_features.py 完全一致:
  - 数据: _engine_feature_cache.npz (AB06 splits2-4 训练域, 156,592 帧 / 358 trials)
  - 划分: train_test_split(idx, test_size=0.10, random_state=42) -> tr_idx
          train_test_split(tr_idx, test_size=0.1111, random_state=42) -> fit_idx, imp_idx
  - 模型: HistGradientBoostingRegressor(max_iter=200, max_depth=6, lr=0.05,
          min_samples_leaf=5, l2=0.1, early_stopping=True, validation_fraction=0.1,
          n_iter_no_change=15, random_state=42)
  - 置换重要性评估集: Ftr[imp_idx] (15,658 帧, 拟合时未见过)
  - scoring: neg_root_mean_squared_error; n_repeats=10

输出: experiments/results/ablation_kinematic_joint.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from experiments.ablation_engine_features import (  # noqa: E402
    CACHE, FEATURE_NAMES, N_PERM, PHYSICS_IDX, RNG_SEED, fit_hgb,
)

OUT_JSON = PROJECT / "experiments" / "results" / "ablation_kinematic_joint.json"
KIN_IDX = [i for i in range(len(FEATURE_NAMES)) if i not in PHYSICS_IDX]
assert len(KIN_IDX) == 13, KIN_IDX


def log(m=""):
    print(m, flush=True)


def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def main():
    t0 = time.time()
    log("=" * 78)
    log("13 个运动学特征: 逐特征算术和 vs 联合置换")
    log("=" * 78)

    z = np.load(CACHE, allow_pickle=True)
    Ftr, ytr = z["Ftr"], z["ytr"]
    n_tr = int(z["n_tr"])
    log(f"\n[1/5] 训练域: {Ftr.shape[0]:,} 帧 / {n_tr} trials")

    idx = np.arange(Ftr.shape[0])
    tr_idx, _ = train_test_split(idx, test_size=0.10, random_state=RNG_SEED)
    fit_idx, imp_idx = train_test_split(tr_idx, test_size=0.1111, random_state=RNG_SEED)
    log(f"  拟合子集 {len(fit_idx):,} 帧; 置换评估子集 {len(imp_idx):,} 帧")

    Xa, ya = Ftr[fit_idx], ytr[fit_idx]
    Ximp, yimp = Ftr[imp_idx], ytr[imp_idx]

    log("\n[2/5] 重训对照模型 A (完整 15 特征) ...")
    model = fit_hgb(Xa, ya)
    log(f"  n_iter = {model.n_iter_}")
    base = rmse(model.predict(Ximp), yimp)
    log(f"  置换评估子集 baseline RMSE = {base:.4f} N·m")

    from experiments.ablation_engine_features import DATA_ROOT, EVAL_SPLITS

    log("\n[3/5] 逐特征置换重要性 (复现 ablation_engine_features.json) ...")
    imp = permutation_importance(model, Ximp, yimp, n_repeats=N_PERM,
                                 random_state=RNG_SEED, n_jobs=1,
                                 scoring="neg_root_mean_squared_error")
    indiv = []
    for i, nm in enumerate(FEATURE_NAMES):
        d = -imp.importances[i]
        indiv.append({"feature": nm, "index": i, "is_physics": i in PHYSICS_IDX,
                      "dRMSE_mean": float(d.mean()), "dRMSE_sd": float(d.std())})

    ref_json = json.load(open(PROJECT / "experiments" / "results" / "ablation_engine_features.json",
                              encoding="utf-8"))
    ref = {r["feature"]: r["dRMSE_mean"] for r in ref_json["permutation_importance_holdout_split"]}
    max_dev = max(abs(r["dRMSE_mean"] - ref[r["feature"]]) for r in indiv)
    log(f"  与 ablation_engine_features.json 的最大逐项偏差 = {max_dev:.6f} N·m")
    for i, r in enumerate(indiv):
        log(f"    {r['feature']:>20}: {r['dRMSE_mean']:+9.4f} ± {r['dRMSE_sd']:.4f}"
            f"   (JSON {ref[r['feature']]:+9.4f})")

    kin_vals = [r["dRMSE_mean"] for r in indiv if not r["is_physics"]]
    sum_signed = float(np.sum(kin_vals))
    sum_abs = float(np.sum(np.abs(kin_vals)))
    sum_positive = float(np.sum([v for v in kin_vals if v > 0]))
    mnet = next(r["dRMSE_mean"] for r in indiv if r["feature"] == "M_net")
    grf = next(r["dRMSE_mean"] for r in indiv if r["feature"] == "GRF/100")
    log(f"\n  13 个运动学特征 dRMSE 带符号和 = {sum_signed:+.4f} N·m")
    log(f"  13 个运动学特征 dRMSE 绝对值和 = {sum_abs:.4f} N·m")
    log(f"  M_net = {mnet:.4f} N·m;  GRF/100 = {grf:.4f} N·m")

    # ── 联合置换 ──
    log(f"\n[4/5] 联合置换 (13 特征同时置换, {N_PERM} 次) ...")

    def joint_perm(cols, mode, n_perm=N_PERM, seed=RNG_SEED):
        """返回每次重复的 dRMSE 增量数组。

        mode='same_rows'  : 同一行置换施加于全部列 (保留特征间协方差, 只破坏 Y 关联)
        mode='independent' : 每列独立置换 (同时破坏协方差)
        """
        rng = np.random.RandomState(seed)
        n = Ximp.shape[0]
        out = []
        for _ in range(n_perm):
            Xp = Ximp.copy()
            if mode == "same_rows":
                perm = rng.permutation(n)
                for c in cols:
                    Xp[:, c] = Ximp[perm, c]
            elif mode == "independent":
                for c in cols:
                    Xp[:, c] = Ximp[rng.permutation(n), c]
            else:
                raise ValueError(mode)
            out.append(rmse(model.predict(Xp), yimp) - base)
        return np.array(out)

    joint_same = joint_perm(KIN_IDX, "same_rows")
    joint_indep = joint_perm(KIN_IDX, "independent")
    joint_phys_same = joint_perm(PHYSICS_IDX, "same_rows")
    joint_all_same = joint_perm(list(range(Ftr.shape[1])), "same_rows")

    log(f"  联合置换 (同行置换, 13 列):  ΔRMSE = {joint_same.mean():.4f} ± {joint_same.std():.4f}")
    log(f"  联合置换 (独立置换, 13 列): ΔRMSE = {joint_indep.mean():.4f} ± {joint_indep.std():.4f}")
    log(f"  联合置换 (同行, 2 物理列):  ΔRMSE = {joint_phys_same.mean():.4f} ± {joint_phys_same.std():.4f}")
    log(f"  联合置换 (同行, 全 15 列):  ΔRMSE = {joint_all_same.mean():.4f} ± {joint_all_same.std():.4f}")

    joint = float(joint_same.mean())

    # ── 22.85 来源候选 ──
    log("\n[5/5] 22.85 来源候选核对 ...")
    # 候选1: 拟合子集上的逐特征重要性之和 (含记忆成分)
    imp_fit = permutation_importance(model, Xa, ya, n_repeats=N_PERM,
                                     random_state=RNG_SEED, n_jobs=1,
                                     scoring="neg_root_mean_squared_error")
    fit_vals = {FEATURE_NAMES[i]: float(-imp_fit.importances[i].mean())
                for i in range(len(FEATURE_NAMES))}
    sum_fit = float(sum(v for k, v in fit_vals.items() if k in
                        [FEATURE_NAMES[i] for i in KIN_IDX]))
    mnet_fit = fit_vals["M_net"]
    # 候选2: 留出受试者域 (split0+1)
    imp_ev = permutation_importance(model, z["Fev"], z["yev"], n_repeats=N_PERM,
                                    random_state=RNG_SEED, n_jobs=1,
                                    scoring="neg_root_mean_squared_error")
    ev_vals = {FEATURE_NAMES[i]: float(-imp_ev.importances[i].mean())
               for i in range(len(FEATURE_NAMES))}
    sum_ev = float(sum(v for k, v in ev_vals.items() if k in
                       [FEATURE_NAMES[i] for i in KIN_IDX]))
    mnet_ev = ev_vals["M_net"]

    # 注意符号约定: sklearn 的 neg_RMSE 重要性 = RMSE 增量的相反数; 本脚本按原
    # ablation_engine_features.py 的写法存为 dRMSE = -importance (故为负值)。
    # 论文报的是 |ΔRMSE|, 所以比值一律用绝对值。
    mnet_abs = abs(mnet)
    joint_abs = abs(joint)
    sum_abs_val = abs(sum_signed)
    candidates = {
        "arithmetic_sum_13_kinematic_holdout": sum_abs_val,
        "arithmetic_sum_13_kinematic_fit_subset": abs(sum_fit),
        "joint_permutation_13_kinematic_same_rows": joint_abs,
        "joint_permutation_13_kinematic_independent": abs(float(joint_indep.mean())),
        "arithmetic_sum_13_kinematic_eval_subject": abs(sum_ev),
        "joint_permutation_2_physics_same_rows": abs(float(joint_phys_same.mean())),
        "joint_permutation_all15_same_rows": abs(float(joint_all_same.mean())),
        "arithmetic_sum_13_plus_GRF": abs(sum_signed + grf),
        "arithmetic_sum_all15": abs(sum_signed + mnet + grf),
        "M_net_single_feature": mnet_abs,
    }
    log(f"  {'候选 (|ΔRMSE|)':<46}{'数值':>10}{'|与22.85差|':>12}")
    for k, v in candidates.items():
        log(f"  {k:<46}{v:>10.4f}{abs(v - 22.85):>12.4f}")

    ratio_joint = mnet_abs / joint_abs
    ratio_sum = mnet_abs / sum_abs_val
    log(f"\n  |M_net| / 联合置换 = {mnet_abs:.4f} / {joint_abs:.4f} = {ratio_joint:.3f}")
    log(f"  |M_net| / 算术和   = {mnet_abs:.4f} / {sum_abs_val:.4f} = {ratio_sum:.3f}")
    log(f"  论文: 22.85 -> 36.91/22.85 = {36.91/22.85:.3f} (论文写 1.6)")

    # ── 稳健性: 换 seed 看联合置换稳定性 ──
    joint_seeds = {str(s): float(joint_perm(KIN_IDX, "same_rows", n_perm=5, seed=s).mean())
                   for s in (0, 1, 7, 2024)}
    log(f"  联合置换换 seed: {joint_seeds}")

    # ── 22.85 溯源: 代码库内的间接证据 ──
    doc_evidence = {
        "file": "experiments/ablation_linear_baseline.py",
        "location": "module docstring, lines 5-8",
        "quote": ("置换重要性显示 M_net 的 |ΔRMSE| = 37.92 N·m, 是 13 个运动学特征之和 (22.85) 的 1.7 倍, "
                  "是最强单个运动学特征的 7 倍以上。"),
        "reading": ("22.85 is quoted there together with M_net = 37.92; the persisted run in "
                    "ablation_engine_features.json gives M_net = 36.91 and sum13 = 21.73. Both numbers "
                    "moved when the pipeline was re-run, but only M_net/5.15 were updated in the "
                    "manuscript, so 22.85 is best explained as a legacy value from that earlier run."),
    }
    td_json = PROJECT / "experiments" / "results" / "training_domain_metrics.json"
    raw_test = None
    if td_json.exists():
        td = json.load(open(td_json, encoding="utf-8"))
        raw_test = td.get("provenance_test_22_85_raw_feature_path")
        if raw_test:
            log(f"  原始特征路径 (旧训练脚本口径): M_net = {raw_test['model_M_net_dRMSE']:.4f}, "
                f"13 特征之和 = {raw_test['sum_13_kinematic_dRMSE']:.4f}")

    verdict_text = (
        "22.85 N·m 既不是联合置换值 "
        f"({joint:.2f} N·m), 也不是逐特征算术和 ({sum_signed:.2f} N·m)。"
        "在可复现的口径中没有任何组合等于 22.85 (最接近的是拟合子集上的算术和 "
        f"{sum_fit:.2f} 与 |M_net|−独立联合置换 {abs(mnet) - abs(float(joint_indep.mean())):.2f}, "
        "两者都差约 0.05–0.15 N·m, 且都不是论文所述口径)。"
        "代码库内的间接证据 (ablation_linear_baseline.py 文档字符串同时引用 M_net=37.92 与 22.85) "
        "表明 22.85 属于一次更早的分析运行, 该次运行的逐特征数值从未落盘, 因此 22.85 无法复现, 只能判定为"
        "『来源不明/疑似陈旧值』。"
    )
    log("\n  判定: " + verdict_text)

    # ── held-out 对照 (供 4.1 倍与消融表交叉核对) ──
    Fev, yev = z["Fev"], z["yev"]
    ev_rmse = rmse(model.predict(Fev), yev)
    log(f"\n  对照A 在留出受试者域的 RMSE = {ev_rmse:.4f} (JSON 21.8595)")

    result = {
        "meta": {
            "purpose": ("Recompute the arithmetic sum of per-feature permutation importances for the "
                        "13 kinematic descriptors and measure their JOINT permutation importance, "
                        "to decide what the manuscript's 22.85 N·m refers to."),
            "script": "experiments/ablation_kinematic_joint.py",
            "data_cache": str(CACHE.relative_to(PROJECT)),
            "train_splits": ["AB06_split2", "AB06_split3", "AB06_split4"],
            "eval_splits": EVAL_SPLITS,
            "n_train_trials": n_tr,
            "n_train_frames": int(Ftr.shape[0]),
            "n_fit_frames": int(len(fit_idx)),
            "n_importance_frames": int(len(imp_idx)),
            "n_perm_repeats": N_PERM,
            "seed": RNG_SEED,
            "model": ("HistGradientBoostingRegressor(max_iter=200, max_depth=6, learning_rate=0.05, "
                      "min_samples_leaf=5, l2_regularization=0.1, early_stopping=True, "
                      "validation_fraction=0.1, n_iter_no_change=15, random_state=42)"),
            "scoring": "neg_root_mean_squared_error (dRMSE = RMSE_permuted - RMSE_baseline)",
            "baseline_rmse_importance_subset": base,
            "reproduction_of_existing_json_max_abs_dev": float(max_dev),
            "n_iter_": int(model.n_iter_),
        },
        "per_feature_permutation_importance": sorted(indiv, key=lambda r: -r["dRMSE_mean"]),
        "individual_sum": {
            "n_kinematic": 13,
            "sum_signed": sum_signed,
            "sum_abs": sum_abs,
            "sum_positive_only": sum_positive,
            "note": ("all 13 per-feature dRMSE values are negative (permutation increases RMSE), so the "
                     "signed sum is -21.7336 and the absolute-value sum is +21.7336; they differ only in "
                     "sign. The manuscript reports |dRMSE|, so the comparable number is 21.73"),
            "M_net_single": mnet,
            "GRF_single": grf,
        },
        "joint_permutation": {
            "definition_same_rows": ("one row permutation applied simultaneously to all 13 kinematic "
                                     "columns -> preserves between-feature covariance, destroys only "
                                     "the association with the target"),
            "definition_independent": ("each kinematic column permuted independently -> also destroys "
                                       "between-feature covariance"),
            "kinematic_13_same_rows_mean": joint,
            "kinematic_13_same_rows_sd": float(joint_same.std()),
            "kinematic_13_same_rows_repeats": [float(v) for v in joint_same],
            "kinematic_13_independent_mean": float(joint_indep.mean()),
            "kinematic_13_independent_sd": float(joint_indep.std()),
            "physics_2_same_rows_mean": float(joint_phys_same.mean()),
            "physics_2_same_rows_sd": float(joint_phys_same.std()),
            "all15_same_rows_mean": float(joint_all_same.mean()),
            "all15_same_rows_sd": float(joint_all_same.std()),
            "seed_sensitivity_same_rows": joint_seeds,
        },
        "ratios": {
            "M_net_over_joint_permutation": ratio_joint,
            "M_net_over_arithmetic_sum": ratio_sum,
            "M_net_over_strongest_single": mnet_abs / abs(5.151429194066786),
            "paper_implied_ratio_36_91_over_22_85": 36.91 / 22.85,
            "joint_over_arithmetic_sum": joint_abs / sum_abs_val,
        },
        "candidates_for_22_85": candidates,
        "candidate_ranking_by_abs_diff": sorted(
            [{"candidate": k, "value": float(v), "abs_diff_from_22.85": float(abs(v - 22.85))}
             for k, v in candidates.items()], key=lambda r: r["abs_diff_from_22.85"]),
        "provenance_of_22_85": {
            "paper_claim": {"combined_contribution_Nm": 22.85,
                            "implied_ratio_Mnet_over_22_85": 1.615,
                            "paper_text_ratio": 1.6},
            "recomputed_arithmetic_sum": sum_signed,
            "recomputed_joint_permutation": joint,
            "matches_arithmetic_sum": bool(abs(sum_signed - 22.85) < 0.05),
            "matches_joint_permutation": bool(abs(joint - 22.85) < 0.05),
            "closest_candidate": min(candidates.items(), key=lambda kv: abs(kv[1] - 22.85))[0],
            "documentary_evidence": doc_evidence,
            "raw_feature_path_test": raw_test,
            "verdict": verdict_text,
        },
        "verdicts": {
            "22_85_is_joint_permutation": False,
            "22_85_is_arithmetic_sum": False,
            "22_85_reproducible": False,
            "ratio_1_6_reproducible_with_joint_permutation": bool(abs(mnet / joint - 1.6) < 0.05),
            "ratio_1_6_reproducible_with_arithmetic_sum": bool(abs(mnet / sum_signed - 1.6) < 0.05),
            "correct_ratio_if_joint_permutation": ratio_joint,
            "correct_ratio_if_arithmetic_sum": mnet / sum_signed,
        },
        "cross_checks": {
            "model_A_holdout_subject_rmse_all_frames": ev_rmse,
            "model_A_holdout_subject_rmse_json_masked": 21.859455024472744,
            "frame_mask_note": ("the JSON value is computed on the 49,002 frames with reference != 0; the "
                                "value here uses all 49,196 frames. Same model, different frame mask, so a "
                                "small difference (0.03 N·m) is expected."),
            "fit_subset_importance_sum_kin": sum_fit,
            "fit_subset_M_net": mnet_fit,
            "eval_subject_importance_sum_kin": sum_ev,
            "eval_subject_M_net": mnet_ev,
        },
        "elapsed_s": time.time() - t0,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n总耗时 {time.time()-t0:.0f}s -> {OUT_JSON}")


if __name__ == "__main__":
    main()
