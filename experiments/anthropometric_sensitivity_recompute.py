#!/usr/bin/env python3
"""
anthropometric_sensitivity_recompute.py — 人体测量敏感性分析复算
==============================================================
论文 (main.tex:181, Supplementary S5) 的原句:
  "a ±20 kg change in body mass changed mean knee moment RMSE by 4.2 N·m (CV 8.3%)
   and a ±0.15 m change in height by 1.8 N·m (CV 3.6%)"
  "... largest deviations occurred at the extremes (55 kg / 1.95 m and 95 kg / 1.60 m),
   where the combined effect produced RMSE changes up to 6.1 N·m (12.0%)."

Supplementary S5 方法:
  - 受试者 AB06, 运动学保持不变;
  - 体质量 55–95 kg, 步长 5 kg (基线 74.8 kg);
  - 身高 1.60–1.95 m, 步长 0.05 m (基线 1.80 m);
  - 每个组合都用**不含 GBM 校正**的完整物理模型重跑全部 97 个评估 trial;
  - 记录相对基线的膝力矩 RMSE。

仓库中**没有**任何脚本或 JSON 保存过这项分析 (见 experiments/crosscheck_data_figures.py:
"Supplementary S5 的敏感性结果未在 results/*.json 中落盘")。本脚本按 S5 描述重建该分析,
并同时给出多种「variation / CV」定义, 以判定论文的 4.2 / 8.3% 与 1.8 / 3.6% 对应哪一种。

输出: experiments/results/anthropometric_sensitivity.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

DATA_ROOT = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
EVAL_SPLITS = ["AB06_split0", "AB06_split1"]
OUT_JSON = PROJECT / "experiments" / "results" / "anthropometric_sensitivity.json"
CACHE = PROJECT / "experiments" / "results" / "_tmp_retrain" / "eval_trials_kinematics.npz"

BASE = {"weight": 74.8, "height": 180.0, "age": 28,
        "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}
PEAK_THRESH = 150.0

MASSES = [55, 60, 65, 70, 75, 80, 85, 90, 95]          # kg, 5 kg 步长
HEIGHTS = [160, 165, 170, 175, 180, 185, 190, 195]     # cm, 0.05 m 步长


def log(m=""):
    print(m, flush=True)


def load_trials():
    """载入 97 个评估 trial 的运动学/参考力矩 (与主分析同一筛选)。"""
    if CACHE.exists():
        z = np.load(CACHE, allow_pickle=True)
        trials = []
        for i in range(int(z["n"])):
            trials.append({"name": str(z[f"name_{i}"]),
                           "angle": z[f"angle_{i}"], "hip": z[f"hip_{i}"],
                           "ankle": z[f"ankle_{i}"], "gt": z[f"gt_{i}"],
                           "fps": float(z[f"fps_{i}"])})
        log(f"  载入缓存: {len(trials)} trials")
        return trials

    trials = []
    for sp in EVAL_SPLITS:
        d = DATA_ROOT / sp
        for td in sorted(x for x in d.glob("trial_*") if x.is_dir()):
            kin = sorted(td.glob("*kinematics*.csv"))
            dyn = sorted(td.glob("*dynamics*.csv"))
            if not kin or not dyn:
                continue
            dk = pd.read_csv(kin[0])
            dd = pd.read_csv(dyn[0])
            if "knee_angle_r" not in dk.columns or "knee_angle_r" not in dd.columns:
                continue
            angle = dk["knee_angle_r"].values.astype(float)
            gt = -dd["knee_angle_r"].values.astype(float)
            if float(np.max(np.abs(gt))) > PEAK_THRESH:
                continue
            dt = float(np.mean(np.diff(dk["time"])))
            trials.append({
                "name": f"{sp}/{td.name}",
                "angle": angle,
                "hip": dk.get("hip_flexion_r", pd.Series(np.zeros(len(dk)))).values.astype(float),
                "ankle": dk.get("ankle_angle_r", pd.Series(np.zeros(len(dk)))).values.astype(float),
                "gt": gt,
                "fps": 1.0 / dt,
            })
    save = {"n": len(trials)}
    for i, t in enumerate(trials):
        for k in ("name", "angle", "hip", "ankle", "gt", "fps"):
            save[f"{k}_{i}"] = np.array(t[k])
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CACHE, **save)
    log(f"  已缓存 {len(trials)} trials -> {CACHE.name}")
    return trials


def run_condition(trials, weight, height):
    """无 GBM 校正的物理模型; 返回 pooled RMSE、帧数与逐 trial RMSE。"""
    seg = BodySegmentParams({**BASE, "weight": weight, "height": height})
    eng = BiomechEngine(seg, position="站立")
    sse, n_tot = 0.0, 0
    per_trial = []
    for t in trials:
        bio = eng.process(angles_deg=t["angle"].tolist(), fps=t["fps"],
                          frame_phases=None, gait_speed_ms=1.2,
                          hip_angles_deg=t["hip"].tolist(),
                          ankle_angles_deg=t["ankle"].tolist())
        est = np.array(bio["torque_net"], dtype=float)
        gt = t["gt"]
        L = min(len(est), len(gt))
        est, gt = est[:L], gt[:L]
        m = np.isfinite(est) & np.isfinite(gt) & (gt != 0)
        if int(m.sum()) < 20:
            continue
        e = est[m] - gt[m]
        sse += float(np.sum(e ** 2))
        n_tot += int(m.sum())
        per_trial.append(float(np.sqrt(np.mean(e ** 2))))
    per_trial = np.array(per_trial)
    return {
        "weight_kg": float(weight),
        "height_cm": float(height),
        "pooled_rmse": float(np.sqrt(sse / n_tot)),
        "n_frames": int(n_tot),
        "trial_rmse_mean": float(per_trial.mean()),
        "trial_rmse_sd": float(per_trial.std(ddof=1)),
        "n_trials": int(per_trial.size),
        "per_trial_rmse": [float(v) for v in per_trial],
    }


def stats_block(values):
    v = np.asarray(values, dtype=float)
    return {
        "n_conditions": int(v.size),
        "mean": float(v.mean()),
        "sd_ddof0": float(v.std(ddof=0)),
        "sd_ddof1": float(v.std(ddof=1)) if v.size > 1 else float("nan"),
        "cv_pct_ddof0": float(100 * v.std(ddof=0) / v.mean()),
        "cv_pct_ddof1": float(100 * v.std(ddof=1) / v.mean()) if v.size > 1 else float("nan"),
        "min": float(v.min()),
        "max": float(v.max()),
        "range": float(v.max() - v.min()),
        "half_range": float((v.max() - v.min()) / 2),
        "mean_abs_dev_from_mean": float(np.mean(np.abs(v - v.mean()))),
    }


def main():
    t0 = time.time()
    log("=" * 78)
    log("人体测量敏感性分析 (无 GBM 校正物理模型, 97 个评估 trial)")
    log("=" * 78)

    log("\n[1/4] 载入评估 trials ...")
    trials = load_trials()
    log(f"  n = {len(trials)} (论文 97)")

    log("\n[2/4] 基线条件 (74.8 kg / 180 cm) ...")
    base = run_condition(trials, BASE["weight"], BASE["height"])
    log(f"  pooled RMSE = {base['pooled_rmse']:.4f} N·m ({base['n_frames']:,} 帧)")
    log(f"  trial 级    = {base['trial_rmse_mean']:.4f} ± {base['trial_rmse_sd']:.4f}")
    log(f"  对照: ablation_engine_features.json 的未校正基线 pooled = 51.5678 (49,002 帧), "
        f"trial 级 53.22")

    log("\n[3/4] 完整 9x8 网格 (质量 x 身高) ...")
    grid = []
    for w in MASSES:
        for h in HEIGHTS:
            r = run_condition(trials, w, h)
            r["is_baseline"] = False
            grid.append(r)
        log(f"  weight={w:>5} kg 完成 ({len(grid)} 条件)")

    log("\n[3b/4] 身高边缘扫描 (质量固定为基线 74.8 kg) ...")
    height_sweep_runs = {}
    for h in HEIGHTS:
        if abs(h - BASE["height"]) < 1e-9:
            height_sweep_runs[h] = dict(base)
        else:
            height_sweep_runs[h] = run_condition(trials, BASE["weight"], h)
        log(f"  height={h:>5} cm: {height_sweep_runs[h]['pooled_rmse']:.3f} N·m")

    def rmse_at(w, h):
        for r in grid:
            if abs(r["weight_kg"] - w) < 1e-9 and abs(r["height_cm"] - h) < 1e-9:
                return r["pooled_rmse"]
        raise KeyError((w, h))

    log("\n[4/4] 汇总 ...")
    base_rmse = base["pooled_rmse"]
    # 边缘扫描 1: 固定身高=180, 变质量 (全部取自网格)
    mass_sweep = [rmse_at(w, 180) for w in MASSES]
    # 边缘扫描 2: 固定质量=74.8, 变身高
    height_sweep = [height_sweep_runs[h]["pooled_rmse"] for h in HEIGHTS]
    # 网格平均口径
    mass_marginal_avg = [float(np.mean([rmse_at(w, h) for h in HEIGHTS])) for w in MASSES]
    height_marginal_avg = [float(np.mean([rmse_at(w, h) for w in MASSES])) for h in HEIGHTS]

    mass_delta = [v - base_rmse for v in mass_sweep]
    height_delta = [v - base_rmse for v in height_sweep]

    def variation_block(sweep, delta, label):
        st = stats_block(sweep)
        return {
            "label": label,
            "conditions": [float(v) for v in sweep],
            "delta_vs_baseline": [float(v) for v in delta],
            "rmse_stats_across_conditions": st,
            "mean_abs_delta": float(np.mean(np.abs(delta))),
            "sd_delta_ddof0": float(np.std(delta, ddof=0)),
            "max_abs_delta": float(np.max(np.abs(delta))),
            "range_delta": float(np.max(delta) - np.min(delta)),
            "cv_of_rmse_pct": st["cv_pct_ddof0"],
            "cv_of_delta_pct": float(100 * np.std(delta, ddof=0) / np.mean(sweep)),
        }

    mass_block = variation_block(mass_sweep, mass_delta,
                                 "body mass 55-95 kg (5 kg steps), height fixed at 180 cm")
    height_block = variation_block(height_sweep, height_delta,
                                   "height 160-195 cm (5 cm steps), mass fixed at 74.8 kg")
    mass_block_avg = variation_block(mass_marginal_avg,
                                     [v - base_rmse for v in mass_marginal_avg],
                                     "body mass sweep, averaged over all 8 heights")
    height_block_avg = variation_block(height_marginal_avg,
                                       [v - base_rmse for v in height_marginal_avg],
                                       "height sweep, averaged over all 9 masses")

    corners = {
        "55kg_195cm": rmse_at(55, 195),
        "95kg_160cm": rmse_at(95, 160),
        "55kg_160cm": rmse_at(55, 160),
        "95kg_195cm": rmse_at(95, 195),
    }
    corner_block = {
        k: {"rmse": float(v), "delta_vs_baseline": float(v - base_rmse),
            "delta_pct": float(100 * (v - base_rmse) / base_rmse)}
        for k, v in corners.items()
    }
    max_grid_abs_delta = float(np.max(np.abs([r["pooled_rmse"] - base_rmse for r in grid])))

    log(f"  基线 pooled RMSE = {base_rmse:.4f}")
    log(f"  质量扫描 (180cm): " + ", ".join(f"{w}kg={v:.2f}" for w, v in zip(MASSES, mass_sweep)))
    log(f"    均值 {np.mean(mass_sweep):.3f}, SD(ddof0) {np.std(mass_sweep):.3f}, "
        f"CV {100*np.std(mass_sweep)/np.mean(mass_sweep):.2f}%, "
        f"range {max(mass_sweep)-min(mass_sweep):.3f}, mean|delta| {np.mean(np.abs(mass_delta)):.3f}")
    log(f"  身高扫描 (74.8kg): " + ", ".join(f"{h}cm={v:.2f}" for h, v in zip(HEIGHTS, height_sweep)))
    log(f"    均值 {np.mean(height_sweep):.3f}, SD(ddof0) {np.std(height_sweep):.3f}, "
        f"CV {100*np.std(height_sweep)/np.mean(height_sweep):.2f}%, "
        f"range {max(height_sweep)-min(height_sweep):.3f}, mean|delta| {np.mean(np.abs(height_delta)):.3f}")
    log(f"  极端组合: " + ", ".join(f"{k}={v['rmse']:.2f} (Δ{v['delta_vs_baseline']:+.2f}, "
                                    f"{v['delta_pct']:+.1f}%)" for k, v in corner_block.items()))
    log(f"  网格最大 |ΔRMSE| = {max_grid_abs_delta:.3f}")

    def verdict(reported_delta, reported_cv, block, block_avg):
        st = block["rmse_stats_across_conditions"]
        cands = {
            "sd_of_rmse_across_conditions": (st["sd_ddof0"], block["cv_of_rmse_pct"]),
            "sd_of_rmse_across_conditions_ddof1": (st["sd_ddof1"], st["cv_pct_ddof1"]),
            "mean_abs_delta": (block["mean_abs_delta"], block["cv_of_delta_pct"]),
            "half_range": (st["half_range"], block["cv_of_rmse_pct"]),
            "range": (st["range"], block["cv_of_rmse_pct"]),
            "sd_grid_averaged": (block_avg["rmse_stats_across_conditions"]["sd_ddof0"],
                                 block_avg["cv_of_rmse_pct"]),
        }
        best = min(cands.items(), key=lambda kv: abs(kv[1][0] - reported_delta))
        return {
            "paper_delta": reported_delta,
            "paper_cv_pct": reported_cv,
            "candidates": {k: {"delta": float(v[0]), "cv_pct": float(v[1])}
                           for k, v in cands.items()},
            "closest_candidate": best[0],
            "closest_delta": float(best[1][0]),
            "closest_cv_pct": float(best[1][1]),
            "delta_abs_error": float(abs(best[1][0] - reported_delta)),
            "cv_abs_error_pct_points": float(abs(best[1][1] - reported_cv)),
            "consistent_with_paper": bool(abs(best[1][0] - reported_delta) <= 0.25
                                          and abs(best[1][1] - reported_cv) <= 1.0),
        }

    mass_verdict = verdict(4.2, 8.3, mass_block, mass_block_avg)
    height_verdict = verdict(1.8, 3.6, height_block, height_block_avg)
    log(f"\n  质量: 论文 4.2 / 8.3% -> 最接近口径 {mass_verdict['closest_candidate']}: "
        f"{mass_verdict['closest_delta']:.3f} / {mass_verdict['closest_cv_pct']:.2f}%")
    log(f"  身高: 论文 1.8 / 3.6% -> 最接近口径 {height_verdict['closest_candidate']}: "
        f"{height_verdict['closest_delta']:.3f} / {height_verdict['closest_cv_pct']:.2f}%")

    result = {
        "meta": {
            "purpose": ("Re-run the anthropometric sensitivity analysis described in Supplementary S5 / "
                        "main.tex:181, which had no script or JSON in the repository."),
            "script": "experiments/anthropometric_sensitivity_recompute.py",
            "protocol_source": ("Supplementary S5 (supplementary.tex:100-128): mass 55-95 kg in 5 kg "
                                "steps, height 1.60-1.95 m in 0.05 m steps, uncorrected physical model, "
                                "all 97 evaluation trials, RMSE relative to the AB06 baseline reference"),
            "baseline_subject": BASE,
            "eval_splits": EVAL_SPLITS,
            "n_eval_trials": int(len(trials)),
            "n_eval_frames": int(base["n_frames"]),
            "correction_model": None,
            "mass_values_kg": MASSES,
            "height_values_cm": HEIGHTS,
            "n_grid_conditions": len(grid),
            "rmse_definition": ("pooled frame-level RMSE between uncorrected physical knee moment and "
                                "reference (-dynamics knee_angle_r), frames with reference != 0"),
            "baseline_pooled_rmse": base_rmse,
            "cross_check_uncorrected_baseline_json": 51.56777348126601,
            "cross_check_uncorrected_trial_mean_json": 53.22,
            "baseline_trial_level": {"mean": base["trial_rmse_mean"], "sd": base["trial_rmse_sd"],
                                     "n": base["n_trials"]},
        },
        "mass_sweep_fixed_height_180": {
            **mass_block,
            "paper_values": {"delta_Nm": 4.2, "cv_pct": 8.3},
            "verdict": mass_verdict,
        },
        "height_sweep_fixed_mass_74_8": {
            **height_block,
            "paper_values": {"delta_Nm": 1.8, "cv_pct": 3.6},
            "verdict": height_verdict,
        },
        "mass_sweep_averaged_over_heights": mass_block_avg,
        "height_sweep_averaged_over_masses": height_block_avg,
        "extreme_corners": {
            "values": corner_block,
            "max_abs_delta_over_whole_grid": max_grid_abs_delta,
            "paper_values": {"max_delta_Nm": 6.1, "max_delta_pct": 12.0,
                             "corners_named": ["55 kg / 1.95 m", "95 kg / 1.60 m"]},
        },
        "grid": [{k: v for k, v in r.items() if k != "per_trial_rmse"} for r in grid],
        "elapsed_s": time.time() - t0,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n总耗时 {time.time()-t0:.0f}s -> {OUT_JSON}")


if __name__ == "__main__":
    main()
