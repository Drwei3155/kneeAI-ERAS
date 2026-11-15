#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evaluate_all_subjects.py — 逐受试者评估（物理模型 vs GBM 校正）
================================================================================
用途
--------------------------------------------------------------------------------
把 run_final_analysis.py 在 AB06（split0+1，97 trials / 49,002 frames）上建立的
评估口径，原样推广到任意受试者，并额外报告两项"GBM 是否只是两参数仿射缩放"的
诊断指标。

**本脚本不重新实现任何物理/指标逻辑**：
  * 物理模型直接调用 core.biomech_engine.BiomechEngine（与 run_final_analysis.py
    完全相同的构造与 process 参数：position="站立"、gait_speed_ms=1.2、
    frame_phases=None、传入髋/踝角）；
  * trial 过滤与 run_final_analysis.py 相同：peak |reference knee moment| < 150 N·m；
  * 帧掩码相同：~isnan(est) & ~isnan(gt) & (gt != 0)（动力学 CSV 首/末帧为 0）；
  * within-trial ICC(2,1) 使用 run_final_analysis.py 同一公式（Koo & Li 2016）。

每个受试者输出 5 个量（均对"未校正物理模型"和"GBM 校正"各算一遍）：
  a) pooled frame-level RMSE
  b) mean within-trial ICC(2,1)（± trial 间 SD）
  c) pooled frame-level Pearson r
  d) 两参数 OLS 复现误差：reference ≈ a·(物理输出) + b，比较该仿射映射与 GBM
     校正输出的关系（两种口径，见下）
  e) 常数预测器：以 reference 均值为估计的 pooled RMSE

(d) 项的两种口径（论文里的 0.2% 属于口径 D1，不是 D2）
--------------------------------------------------------------------------------
  D1 "精度差"（论文口径 / ablation_linear_baseline.py）：
       |RMSE_affine - RMSE_GBM| / RMSE_GBM × 100
     即"两参数仿射映射作为估计器，其 pooled RMSE 与 GBM 的 pooled RMSE 相差多少"。
     论文的 0.2% = 22.00 vs 21.96 N·m，是在**训练帧上拟合仿射系数、在留出帧上
     评估**、且 GBM 是**在同一训练子集上重训的对照模型 A** 时得到的（见
     experiments/ablation_linear_baseline.py 与 ablation_engine_features.py）。
     用本脚本的逐受试者口径（仿射在受试者自身帧上拟合、GBM 用已发布模型）得到
     的 AB06 值**不会**等于 0.2%；两者的差异已由
     experiments/verify_affine_02pct.py 单独复现并写入 JSON。
  D2 "输出差"（本任务描述的字面口径）：
       RMSE(affine_out - GBM_out) / RMSE(GBM_out vs reference) × 100
     以及相对 GBM 输出自身的 SD / 平均绝对值。它度量两个估计器输出之间的距离，
     与 D1 的含义不同，两者都报告以免口径混淆。

用法
--------------------------------------------------------------------------------
    .venv\\Scripts\\python.exe experiments\\evaluate_all_subjects.py                # 全部 7 个受试者
    .venv\\Scripts\\python.exe experiments\\evaluate_all_subjects.py --subjects AB06  # 只跑自校验
    .venv\\Scripts\\python.exe experiments\\evaluate_all_subjects.py --subjects AB09 AB10 ...
    .venv\\Scripts\\python.exe experiments\\evaluate_all_subjects.py --params ab06      # 敏感性：全部用 AB06 人体测量

输出
--------------------------------------------------------------------------------
    experiments/results/per_subject_evaluation.json
    （--params ab06 时默认 per_subject_evaluation_ab06params.json）

自校验门禁
--------------------------------------------------------------------------------
若 --subjects 含 AB06，脚本先只跑 AB06，并把结果与已发表锚点逐项比对
（rel err < 0.5%）。任一项不通过 → 打印明细、写 JSON、**不继续跑其他受试者**，
退出码 2（可用 --force 覆盖）。门禁项定义见 PAPER_AB06。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

# ══════════════════════════════════════════════════════════════════════
#  配置（与 run_final_analysis.py 一致）
# ══════════════════════════════════════════════════════════════════════
DATA_ROOT = PROJECT / "experiments" / "results" / "run_addbiomech"
DEFAULT_MODEL = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
RESULTS_DIR = PROJECT / "experiments" / "results"
DEFAULT_OUT = RESULTS_DIR / "per_subject_evaluation.json"
OUT_AB06PARAMS = RESULTS_DIR / "per_subject_evaluation_ab06params.json"
AFFINE_CHECK_JSON = RESULTS_DIR / "affine_02pct_reproduction.json"

TORQUE_PEAK_THRESH = 150.0          # N·m, 与 run_final_analysis.py 相同
LEVEL_GROUND_SPLITS = ["split0", "split1"]

ALL_SUBJECTS = ["AB06", "AB07", "AB09", "AB10", "AB11", "AB12", "AB13"]
NEW_SUBJECTS = ["AB09", "AB10", "AB11", "AB12", "AB13"]   # 只作测试，绝不训练

# AB06 主分析固定的人体测量参数（run_final_analysis.py:51-54）
PATIENT_AB06 = {
    "weight": 74.8, "height": 180.0, "age": 28,
    "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他",
}
# 新受试者的年龄/性别在提取产物中未保留（subject_info.json 只有 mass/height，
# age = -1）。年龄统一取 28（与 AB06 相同），性别默认按“男”处理；二者在本引擎中只
# 通过 ExtendedCorrectionModel 影响 torq_max 的截断上限与常模百分位——但截断上限
# 会决定 GBM 校正的饱和比例，故 --gender/--age 可覆盖，且另做了敏感性运行。
ASSUMED_AGE = 28
ASSUMED_GENDER = "男"

# 提取产物中缺少 subject_info.json 的受试者 → 回退到论文记载的人体测量。
# AB07: main.tex "AB07 (female, 55 kg, 1.65 m, BMI 20.2 kg/m²)"。
# 注意：论文中 AB07 的物理模型数字（30.91 ± 9.09 等）实际是用 AB06 参数跑出来的
# （见 experiments/ab07_with_gbm.py 记录的既有缺陷），故本脚本的 AB07 数字不会
# 等于论文值；用 --params ab06 才能复现论文口径。
FALLBACK_DEMOGRAPHICS = {
    "AB07": {"mass_kg": 55.0, "height_m": 1.65, "gender": "女",
             "source": "main.tex (paper-reported): female, 55 kg, 1.65 m"},
}

# ── 新受试者的真实年龄/性别（2026-10-21 直接读自 b3d 头部，两次核实一致）──
# SubjectOnDiskHeader 字段 13 = biological_sex，字段 16 = age_years。
# 提取脚本未写出这两列（all_splits_summary.csv 的 age 恒为 -1），故在此显式记录；
# 它们只影响 torq_max 截断上限与常模百分位，但截断上限决定 GBM 校正的饱和比例。
TRUE_DEMOGRAPHICS = {
    "AB09": {"age": 21, "gender": "女"},
    "AB10": {"age": 22, "gender": "男"},
    "AB11": {"age": 21, "gender": "男"},
    "AB12": {"age": 24, "gender": "男"},
    "AB13": {"age": 19, "gender": "男"},
}

# ── 已发表锚点（AB06, 97 trials / 49,002 frames）──
# 来源：main.tex（Tier 2）、final_analysis / ablation_engine_features.json
# 注意（2026-10-21 核查）：论文表 2 与摘要中"pooled frame-level Pearson r"一行的
# 0.283（未校正）/0.226（校正后），其真实口径是**逐 trial r 的均值**（run_final_analysis.py
# 打印的 "r = 0.226 ± 0.208" 来自 arr_r = 逐 trial r 数组）；真正的池化帧级 r 是
# 0.0845（未校正）/ 0.1358（校正后）——后者与 ablation_engine_features.py:293
# 标注的"论文 0.1358"一致。本脚本两种口径都输出、都进门禁，以免混淆。
PAPER_AB06 = {
    "n_trials": 97,                     # exact
    "n_frames": 49002,                  # exact
    "gbm_pooled_rmse": 24.533,          # main.tex: pooled frame-level RMSE
    "gbm_trial_rmse_mean": 26.78,       # 逐 trial RMSE 的均值（"26.78 ± 7.38"）
    "gbm_trial_rmse_sd": 7.38,
    "gbm_icc21_mean": 0.144,            # mean within-trial ICC(2,1)
    "gbm_icc21_sd": 0.151,
    "gbm_trial_r_mean": 0.226,          # 表 2 "0.226" 的真实口径 = 逐 trial r 均值
    "gbm_trial_r_sd": 0.208,
    "gbm_pooled_r": 0.1358,             # 真·池化帧级 r（论文内部记录的 0.1358）
    "phys_pooled_rmse": 51.57,          # ablation_engine_features.json
    "phys_trial_rmse_mean": 53.22,      # 表 2 "Knee, no GBM"
    "phys_trial_rmse_sd": 15.53,
    "phys_trial_r_mean": 0.283,         # 表 2 "0.283" 的真实口径 = 逐 trial r 均值
    "phys_pooled_r": 0.0845,            # ablation JSON physics_baseline r_est_gt
    "const_rmse": 21.75,                # 常数预测器 pooled RMSE
}
REL_TOL = 0.005                          # 0.5% 相对误差


# ══════════════════════════════════════════════════════════════════════
#  指标实现（与 run_final_analysis.py 逐行一致，勿改）
# ══════════════════════════════════════════════════════════════════════
def icc_2_1_within_trial(est: np.ndarray, gt: np.ndarray) -> float:
    """标准 ICC(2,1) 绝对一致性、单次测量（Koo & Li 2016）。

    与 run_final_analysis.py:111-131 完全相同：把每个 trial 的帧视为 subjects，
    估计与参考视为两次测量。
    """
    x = np.asarray(est, dtype=float)
    y = np.asarray(gt, dtype=float)
    m = ~np.isnan(x) & ~np.isnan(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 3:
        return float("nan")
    d = np.column_stack([x, y])
    k = 2
    grand = d.mean()
    rm = d.mean(axis=1)
    cm = d.mean(axis=0)
    ss_tot = ((d - grand) ** 2).sum()
    ss_row = ((rm - grand) ** 2).sum() * k
    ss_col = ((cm - grand) ** 2).sum() * n
    ss_err = ss_tot - ss_row - ss_col
    msr = ss_row / (n - 1)
    msc = ss_col / (k - 1)
    mse = ss_err / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / den) if den != 0 else float("nan")


def _natural_key(p: Path):
    """trial_2 排在 trial_10 之前（仅影响输出顺序，不影响任何汇总）。"""
    import re
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name)]


# ══════════════════════════════════════════════════════════════════════
#  数据发现与单 trial 处理
# ══════════════════════════════════════════════════════════════════════
def find_subject_dir(subject: str) -> Path:
    return DATA_ROOT / f"{subject.lower()}_trials"


def read_subject_info(subject: str, splits) -> dict:
    """读取 subject_info.json（AddBiomechanics 原始 mass/height）。"""
    root = find_subject_dir(subject)
    for sp in splits:
        f = root / f"{subject}_{sp}" / "subject_info.json"
        if f.exists():
            with open(f, "r", encoding="utf-8") as fh:
                return json.load(fh)
    return {}


def make_patient(subject: str, info: dict, params_mode: str,
                 age: int | None = None, gender: str | None = None) -> dict:
    """构造 BodySegmentParams 的输入。

    params_mode="subject": 用该受试者自身 mass/height（AB06 与硬编码值相同）
    params_mode="ab06"   : 全部用 AB06 参数（复现论文 AB07 那条路径的口径）

    age/gender 未在提取产物中保留，默认取 ASSUMED_AGE / ASSUMED_GENDER；
    可用 --age/--gender 覆盖以做敏感性分析（它们只影响 torq_max 截断上限与常模
    百分位，通过 clip 间接影响 GBM 校正的饱和比例）。
    """
    if params_mode == "ab06":
        return dict(PATIENT_AB06)
    w = info.get("subject_mass_kg")
    h = info.get("subject_height_m")
    fb = FALLBACK_DEMOGRAPHICS.get(subject, {})
    source = "subject_info.json"
    if w is None or h is None:
        if not fb:
            raise ValueError(
                f"{subject}: subject_info.json 缺少 mass/height，且无回退人体测量记录；"
                f"可用 --params ab06 以 AB06 参数运行")
        w, h = fb["mass_kg"], fb["height_m"]
        source = fb.get("source", "fallback")
    td = TRUE_DEMOGRAPHICS.get(subject, {})
    age_val = age if age is not None else td.get("age", ASSUMED_AGE)
    if gender is not None:
        gender_val, demo_src = gender, "cli"
    elif "gender" in td:
        gender_val, demo_src = td["gender"], "b3d header (字段 13/16)"
    else:
        gender_val, demo_src = fb.get("gender", ASSUMED_GENDER), "fallback/assumed"
    return {
        "weight": float(w), "height": float(h) * 100.0,
        "age": int(age_val),
        "gender": gender_val,
        "weeks_post_op": 52.0, "surgery_type": "其他",
        "anthropometry_source": source,
        "demographics_source": demo_src,
    }


def discover_trials(subject: str, splits):
    """返回 [(split_name, trial_dir, kinematics_path), ...]。"""
    root = find_subject_dir(subject)
    out = []
    for sp in splits:
        d = root / f"{subject}_{sp}"
        if not d.is_dir():
            continue
        for td in sorted((x for x in d.glob("trial_*") if x.is_dir()), key=_natural_key):
            kins = sorted(td.glob("*_kinematics.csv"))
            if not kins:
                continue
            out.append((f"{subject}_{sp}", td, kins[0]))
    return out


def run_trial(kin_file: Path, engine: BiomechEngine):
    """按 run_final_analysis.process_one_trial 的口径跑一个 trial。

    返回 (result_dict | None, skip_reason | None)。不改变任何物理/掩码逻辑。
    """
    dyn_file = kin_file.parent / kin_file.name.replace("_kinematics.csv", "_dynamics.csv")
    if not dyn_file.exists():
        return None, "dynamics CSV missing"
    df_k = pd.read_csv(kin_file)
    df_d = pd.read_csv(dyn_file)
    if "knee_angle_r" not in df_k.columns or "knee_angle_r" not in df_d.columns:
        return None, "no knee_angle_r column"
    dt = float(np.mean(np.diff(df_k["time"]))) if len(df_k) > 1 else 0.005
    fps = 1.0 / max(dt, 0.0001)
    angle = df_k["knee_angle_r"].values.astype(float)
    gt = -df_d["knee_angle_r"].values.astype(float)    # OpenSim 屈肌正 -> 临床伸肌正

    valid = ~np.isnan(gt)
    if np.sum(valid) < 20:
        return None, "too few valid reference frames"
    peak_gt = float(np.max(np.abs(gt[valid])))
    if peak_gt > TORQUE_PEAK_THRESH:
        return None, f"peak reference moment {peak_gt:.1f} N·m > {TORQUE_PEAK_THRESH:.0f}"

    hip = df_k.get("hip_flexion_r", pd.Series(np.zeros(len(df_k)))).values
    ankle = df_k.get("ankle_angle_r", pd.Series(np.zeros(len(df_k)))).values

    try:
        bio = engine.process(
            angles_deg=angle.tolist(), fps=fps, frame_phases=None,
            gait_speed_ms=1.2,
            hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist(),
        )
    except Exception as exc:                                  # noqa: BLE001
        return None, f"engine error: {exc!r}"

    est = np.array(bio.get("torque_net", []), dtype=float)
    if est.size == 0:
        return None, "engine returned empty torque_net"
    n = min(len(est), len(gt), len(angle))
    est, gt_c = est[:n], gt[:n]
    mask = ~np.isnan(est) & ~np.isnan(gt_c) & (gt_c != 0)      # 论文口径
    est, gt_c = est[mask], gt_c[mask]
    if len(est) < 20:
        return None, f"too few frames after masking ({len(est)})"

    return {
        "est": est, "gt": gt_c, "n_frames": int(len(est)), "fps": float(fps),
        "peak_gt_Nm": peak_gt,
        "peak_est_Nm": float(np.max(np.abs(est))),
        "mean_est_Nm": float(np.mean(est)),
        "mean_gt_Nm": float(np.mean(gt_c)),
    }, None


# ══════════════════════════════════════════════════════════════════════
#  逐受试者评估
# ══════════════════════════════════════════════════════════════════════
def _ols_2p(x: np.ndarray, y: np.ndarray):
    """最小二乘 y ≈ a·x + b，返回 (a, b)。"""
    a, b = np.polyfit(np.asarray(x, float), np.asarray(y, float), 1)
    return float(a), float(b)


def _pct(num: float, den: float) -> float:
    return float(100.0 * num / den) if den not in (0.0, None) and np.isfinite(den) else float("nan")


def evaluate_subject(subject: str, model_path: Path, params_mode: str,
                     splits, age=None, gender=None, log=print) -> dict:
    t0 = time.time()
    info = read_subject_info(subject, splits)
    patient = make_patient(subject, info, params_mode, age=age, gender=gender)
    seg = BodySegmentParams(patient)
    eng_phys = BiomechEngine(seg, position="站立", correction_model=None)
    eng_gbm = BiomechEngine(seg, position="站立", correction_model=str(model_path))

    trials = discover_trials(subject, splits)
    log(f"\n[{subject}] 候选 trial {len(trials)} 个 (splits={splits}); "
        f"参数: {patient['weight']:.1f} kg / {patient['height']:.0f} cm / "
        f"age {patient['age']} / {patient['gender']}; "
        f"torq_max_quad={seg.torq_max_quad:.1f} N·m")

    rows, skipped = [], []
    for split_name, tdir, kin in trials:
        r_p, why_p = run_trial(kin, eng_phys)
        if r_p is None:
            skipped.append({"trial": f"{split_name}/{tdir.name}", "reason": why_p})
            continue
        r_g, why_g = run_trial(kin, eng_gbm)
        if r_g is None:
            skipped.append({"trial": f"{split_name}/{tdir.name}", "reason": f"GBM run: {why_g}"})
            continue

        # 两个引擎的帧掩码可能因 NaN 出现差异；用公共掩码保证 pooled 指标可比。
        n = min(len(r_p["est"]), len(r_g["est"]))
        est_p, est_g, gt = r_p["est"][:n], r_g["est"][:n], r_p["gt"][:n]
        common = ~np.isnan(est_p) & ~np.isnan(est_g) & ~np.isnan(gt)
        if common.sum() < 20:
            skipped.append({"trial": f"{split_name}/{tdir.name}",
                            "reason": "too few common frames"})
            continue
        est_p, est_g, gt = est_p[common], est_g[common], gt[common]

        row = {
            "split": split_name, "trial": tdir.name, "n_frames": int(len(gt)),
            "peak_gt_Nm": r_p["peak_gt_Nm"],
            "rmse_phys": float(np.sqrt(np.mean((est_p - gt) ** 2))),
            "rmse_gbm": float(np.sqrt(np.mean((est_g - gt) ** 2))),
            "mae_phys": float(np.mean(np.abs(est_p - gt))),
            "mae_gbm": float(np.mean(np.abs(est_g - gt))),
            "bias_phys": float(np.mean(est_p - gt)),
            "bias_gbm": float(np.mean(est_g - gt)),
            "icc21_phys": icc_2_1_within_trial(est_p, gt),
            "icc21_gbm": icc_2_1_within_trial(est_g, gt),
            "peak_est_phys_Nm": float(np.max(np.abs(est_p))),
            "peak_est_gbm_Nm": float(np.max(np.abs(est_g))),
            "peak_gt_trial_Nm": float(np.max(np.abs(gt))),
        }
        try:
            row["r_phys"] = float(stats.pearsonr(est_p, gt)[0])
            row["r_gbm"] = float(stats.pearsonr(est_g, gt)[0])
        except Exception:                                      # noqa: BLE001
            row["r_phys"] = row["r_gbm"] = float("nan")
        # 逐 trial OLS 斜率（估计 ~ 参考；1.0 = 振幅无压缩）
        row["ols_slope_phys"] = (float(np.polyfit(gt, est_p, 1)[0])
                                 if np.std(est_p) > 0 and np.std(gt) > 0 else float("nan"))
        row["ols_slope_gbm"] = (float(np.polyfit(gt, est_g, 1)[0])
                                if np.std(est_g) > 0 and np.std(gt) > 0 else float("nan"))

        # 逐 trial 两参数仿射（在同一 trial 的帧上拟合并评估）
        a_t, b_t = _ols_2p(est_p, gt)
        aff_t = a_t * est_p + b_t
        row["affine_a"] = a_t
        row["affine_b"] = b_t
        row["rmse_affine"] = float(np.sqrt(np.mean((aff_t - gt) ** 2)))
        row["affine_minus_gbm_rmse"] = float(np.sqrt(np.mean((aff_t - est_g) ** 2)))

        rows.append(row)

    n_trials = len(rows)
    if n_trials == 0:
        raise RuntimeError(f"{subject}: 没有可用 trial（全部被过滤）")

    # ── pooled 帧级数组 ──
    # 重新跑一遍会浪费；直接在循环里累积更省，但为保持代码简单，这里用行内数组。
    # （engine 很快：0.009 s/call。累积版本见 _accumulate，此处复用 rows 的汇总。）
    trial_rmse_p = np.array([r["rmse_phys"] for r in rows])
    trial_rmse_g = np.array([r["rmse_gbm"] for r in rows])
    trial_icc_p = np.array([r["icc21_phys"] for r in rows], dtype=float)
    trial_icc_g = np.array([r["icc21_gbm"] for r in rows], dtype=float)
    trial_r_p = np.array([r["r_phys"] for r in rows], dtype=float)
    trial_r_g = np.array([r["r_gbm"] for r in rows], dtype=float)
    trial_slope_p = np.array([r["ols_slope_phys"] for r in rows], dtype=float)
    trial_slope_g = np.array([r["ols_slope_gbm"] for r in rows], dtype=float)
    trial_rmse_aff = np.array([r["rmse_affine"] for r in rows], dtype=float)
    trial_aff_gap = np.array([r["affine_minus_gbm_rmse"] for r in rows], dtype=float)

    icc_p = trial_icc_p[np.isfinite(trial_icc_p)]
    icc_g = trial_icc_g[np.isfinite(trial_icc_g)]
    r_p_ = trial_r_p[np.isfinite(trial_r_p)]
    r_g_ = trial_r_g[np.isfinite(trial_r_g)]
    sl_p = trial_slope_p[np.isfinite(trial_slope_p)]
    sl_g = trial_slope_g[np.isfinite(trial_slope_g)]

    # 说明：pooled 指标需要逐帧数组，_evaluate_pooled 在一次独立遍历中计算，
    # 避免把 4 万~6 万帧常驻内存两次。
    pooled = _evaluate_pooled(subject, trials, eng_phys, eng_gbm, seg, log=log)

    n_frames = pooled["n_frames"]
    rmse_p = pooled["pooled_rmse_phys"]
    rmse_g = pooled["pooled_rmse_gbm"]

    # ── (d) 两参数 OLS 复现误差：受试者级 pooled ──
    a_s, b_s = pooled["affine_a"], pooled["affine_b"]
    rmse_affine = pooled["pooled_rmse_affine"]
    aff_out = pooled["est_affine"]
    gbm_out = pooled["est_gbm"]
    phys_out = pooled["est_phys"]
    gt_all = pooled["gt"]
    sd_gbm = float(np.std(gbm_out, ddof=1))
    mean_abs_gbm = float(np.mean(np.abs(gbm_out)))
    d_out_rmse = float(np.sqrt(np.mean((aff_out - gbm_out) ** 2)))

    # D1：精度差（论文口径）—— 仿射映射与 GBM 的 pooled RMSE 相对差
    d1_pct = _pct(rmse_affine - rmse_g, rmse_g)
    # D2：输出差（字面口径）—— 两个估计器输出之间的距离
    d2_vs_gbm_rmse_pct = _pct(d_out_rmse, rmse_g)
    d2_vs_gbm_sd_pct = _pct(d_out_rmse, sd_gbm)
    d2_vs_gbm_meanabs_pct = _pct(d_out_rmse, mean_abs_gbm)

    # 逐 trial 版本（D1/D2 的 trial 内口径，均值与中位数都报）
    d1_trial_pct = np.array([
        100.0 * (r["rmse_affine"] - r["rmse_gbm"]) / r["rmse_gbm"] if r["rmse_gbm"] > 0 else np.nan
        for r in rows], dtype=float)
    d2_trial_pct = np.array([
        100.0 * r["affine_minus_gbm_rmse"] / r["rmse_gbm"] if r["rmse_gbm"] > 0 else np.nan
        for r in rows], dtype=float)

    # ── (e) 常数预测器：reference 的 pooled 均值 ──
    const_val = float(np.mean(gt_all))
    const_rmse = float(np.sqrt(np.mean((const_val - gt_all) ** 2)))

    # ── 额外：AB06 仿射系数（仅当受试者不是 AB06 时，检验"缩放不迁移"）──
    return {
        "subject": subject,
        "patient": patient,
        "params_mode": params_mode,
        "subject_info": info,
        "n_candidate_trials": len(trials),
        "n_trials": n_trials,
        "n_frames": n_frames,
        "n_skipped": len(skipped),
        "skipped": skipped,
        "metrics": {
            # (a) pooled frame-level RMSE
            "pooled_rmse_phys": round(rmse_p, 4),
            "pooled_rmse_gbm": round(rmse_g, 4),
            # (b) mean within-trial ICC(2,1)
            "icc21_mean_phys": round(float(icc_p.mean()), 4),
            "icc21_sd_phys": round(float(icc_p.std(ddof=1)), 4),
            "icc21_mean_gbm": round(float(icc_g.mean()), 4),
            "icc21_sd_gbm": round(float(icc_g.std(ddof=1)), 4),
            "icc21_n_phys": int(icc_p.size),
            "icc21_n_gbm": int(icc_g.size),
            # (c) pooled frame-level Pearson r
            "pooled_r_phys": round(float(pooled["pooled_r_phys"]), 4),
            "pooled_r_gbm": round(float(pooled["pooled_r_gbm"]), 4),
            # (d) 两参数 OLS 复现误差
            "affine_a": round(a_s, 6),
            "affine_b": round(b_s, 6),
            "pooled_rmse_affine": round(rmse_affine, 4),
            "d1_affine_vs_gbm_rmse_pct": round(d1_pct, 4),
            "d2_output_distance_rmse_Nm": round(d_out_rmse, 4),
            "d2_output_distance_pct_of_gbm_rmse": round(d2_vs_gbm_rmse_pct, 3),
            "d2_output_distance_pct_of_gbm_sd": round(d2_vs_gbm_sd_pct, 3),
            "d2_output_distance_pct_of_gbm_meanabs": round(d2_vs_gbm_meanabs_pct, 3),
            "d1_trial_mean_pct": round(float(np.nanmean(d1_trial_pct)), 4),
            "d1_trial_median_pct": round(float(np.nanmedian(d1_trial_pct)), 4),
            "d1_trial_min_pct": round(float(np.nanmin(d1_trial_pct)), 4),
            "d1_trial_max_pct": round(float(np.nanmax(d1_trial_pct)), 4),
            "d2_trial_median_pct": round(float(np.nanmedian(d2_trial_pct)), 3),
            # (e) 常数预测器
            "const_value": round(const_val, 4),
            "const_rmse": round(const_rmse, 4),
            "const_pooled_r": round(float(pooled["const_pooled_r"]), 6),
            # 辅助：逐 trial 均值/振幅/偏倚
            "trial_rmse_mean_phys": round(float(trial_rmse_p.mean()), 4),
            "trial_rmse_sd_phys": round(float(trial_rmse_p.std(ddof=1)), 4),
            "trial_rmse_mean_gbm": round(float(trial_rmse_g.mean()), 4),
            "trial_rmse_sd_gbm": round(float(trial_rmse_g.std(ddof=1)), 4),
            "trial_mae_mean_phys": round(float(np.mean([r["mae_phys"] for r in rows])), 4),
            "trial_mae_mean_gbm": round(float(np.mean([r["mae_gbm"] for r in rows])), 4),
            "trial_r_mean_phys": round(float(r_p_.mean()), 4),
            "trial_r_sd_phys": round(float(r_p_.std(ddof=1)), 4),
            "trial_r_mean_gbm": round(float(r_g_.mean()), 4),
            "trial_r_sd_gbm": round(float(r_g_.std(ddof=1)), 4),
            "trial_rmse_affine_mean": round(float(trial_rmse_aff.mean()), 4),
            "trial_affine_minus_gbm_rmse_mean": round(float(trial_aff_gap.mean()), 4),
            "ols_slope_median_phys": round(float(np.median(sl_p)), 4) if sl_p.size else None,
            "ols_slope_median_gbm": round(float(np.median(sl_g)), 4) if sl_g.size else None,
            "peak_est_mean_phys_Nm": round(float(np.mean([r["peak_est_phys_Nm"] for r in rows])), 2),
            "peak_est_mean_gbm_Nm": round(float(np.mean([r["peak_est_gbm_Nm"] for r in rows])), 2),
            "peak_ref_mean_Nm": round(float(np.mean([r["peak_gt_trial_Nm"] for r in rows])), 2),
            "bias_pooled_phys_Nm": round(pooled["pooled_bias_phys"], 4),
            "bias_pooled_gbm_Nm": round(pooled["pooled_bias_gbm"], 4),
            # 引擎对校正量的截断诊断（biomech_engine.py:1427）
            "torq_max_quad_Nm": round(float(seg.torq_max_quad), 2),
            "torq_max_ham_Nm": round(float(seg.torq_max_ham), 2),
            "corr_clip_low_Nm": round(pooled["corr_clip_low_Nm"], 3),
            "corr_clip_high_Nm": round(pooled["corr_clip_high_Nm"], 3),
            "corr_saturation_low_pct": round(pooled["corr_saturation_low_pct"], 2),
            "corr_saturation_high_pct": round(pooled["corr_saturation_high_pct"], 2),
            "corr_mean_Nm": round(pooled["corr_mean_Nm"], 3),
            "corr_max_abs_Nm": round(pooled["corr_max_abs_Nm"], 3),
        },
        "per_trial": rows,
        "elapsed_s": round(time.time() - t0, 1),
    }


def _evaluate_pooled(subject, trials, eng_phys, eng_gbm, seg, log=print) -> dict:
    """第二遍遍历：累积逐帧数组，计算 pooled 指标与仿射诊断。"""
    est_p_all, est_g_all, gt_all = [], [], []
    for split_name, tdir, kin in trials:
        r_p, _ = run_trial(kin, eng_phys)
        if r_p is None:
            continue
        r_g, _ = run_trial(kin, eng_gbm)
        if r_g is None:
            continue
        n = min(len(r_p["est"]), len(r_g["est"]))
        ep, eg, gt = r_p["est"][:n], r_g["est"][:n], r_p["gt"][:n]
        common = ~np.isnan(ep) & ~np.isnan(eg) & ~np.isnan(gt)
        if common.sum() < 20:
            continue
        est_p_all.append(ep[common])
        est_g_all.append(eg[common])
        gt_all.append(gt[common])

    est_phys = np.concatenate(est_p_all)
    est_gbm = np.concatenate(est_g_all)
    gt = np.concatenate(gt_all)

    rmse_phys = float(np.sqrt(np.mean((est_phys - gt) ** 2)))
    rmse_gbm = float(np.sqrt(np.mean((est_gbm - gt) ** 2)))
    r_phys = float(stats.pearsonr(est_phys, gt)[0]) if np.std(est_phys) > 0 else float("nan")
    r_gbm = float(stats.pearsonr(est_gbm, gt)[0]) if np.std(est_gbm) > 0 else float("nan")

    # 受试者级两参数仿射：reference ≈ a·物理输出 + b（在受试者自身帧上最小二乘）
    a, b = _ols_2p(est_phys, gt)
    est_aff = a * est_phys + b
    rmse_aff = float(np.sqrt(np.mean((est_aff - gt) ** 2)))

    const_val = float(np.mean(gt))
    est_const = np.full_like(gt, const_val)
    const_r = float(stats.pearsonr(est_const, gt)[0]) if np.std(est_const) > 0 else float("nan")

    # ── 引擎对 GBM 校正量的截断（biomech_engine.py:1427）──
    # 引擎把校正量限制在 [-torq_max_ham/2, +torq_max_quad/2]；若 GBM 想要减去的量
    # 超过该界，输出会被"饱和"，使引擎输出与"未截断重建"出现系统性差异。
    # 记录截断界与饱和帧比例，用于解释 D1 与论文 0.2% 的口径差异。
    corr = est_gbm - est_phys
    clip_low = -float(seg.torq_max_ham) * 0.5
    clip_high = float(seg.torq_max_quad) * 0.5
    sat_low = float(np.mean(corr <= clip_low + 0.01)) * 100.0
    sat_high = float(np.mean(corr >= clip_high - 0.01)) * 100.0

    return {
        "n_frames": int(len(gt)),
        "pooled_rmse_phys": rmse_phys, "pooled_rmse_gbm": rmse_gbm,
        "pooled_r_phys": r_phys, "pooled_r_gbm": r_gbm,
        "pooled_bias_phys": float(np.mean(est_phys - gt)),
        "pooled_bias_gbm": float(np.mean(est_gbm - gt)),
        "affine_a": a, "affine_b": b, "pooled_rmse_affine": rmse_aff,
        "est_phys": est_phys, "est_gbm": est_gbm, "est_affine": est_aff, "gt": gt,
        "const_pooled_r": const_r,
        "corr_clip_low_Nm": clip_low, "corr_clip_high_Nm": clip_high,
        "corr_saturation_low_pct": sat_low, "corr_saturation_high_pct": sat_high,
        "corr_mean_Nm": float(np.mean(corr)), "corr_max_abs_Nm": float(np.max(np.abs(corr))),
    }


# ══════════════════════════════════════════════════════════════════════
#  自校验门禁
# ══════════════════════════════════════════════════════════════════════
def self_check_ab06(res: dict, affine_check: dict | None, log=print) -> dict:
    m = res["metrics"]
    items = []

    def add(name, expected, measured, mode="rel", tol=REL_TOL):
        if measured is None or (isinstance(measured, float) and not np.isfinite(measured)):
            items.append({"name": name, "expected": expected, "measured": measured,
                          "rel_err_pct": None, "pass": False, "note": "not computable"})
            return
        if mode == "exact":
            ok = int(measured) == int(expected)
            rel = 0.0 if ok else float("nan")
        else:
            rel = abs(measured - expected) / abs(expected) * 100.0 if expected != 0 else float("nan")
            ok = np.isfinite(rel) and rel < tol * 100.0
        items.append({"name": name, "expected": expected, "measured": measured,
                      "rel_err_pct": None if not np.isfinite(rel) else round(rel, 4),
                      "pass": bool(ok)})

    add("trial 数", PAPER_AB06["n_trials"], res["n_trials"], mode="exact")
    add("评估帧数", PAPER_AB06["n_frames"], res["n_frames"], mode="exact")
    # pooled RMSE（校正后）—— 论文正文 24.533
    add("pooled frame-level RMSE（校正后）", PAPER_AB06["gbm_pooled_rmse"], m["pooled_rmse_gbm"])
    # 逐 trial RMSE 均值±SD —— 论文 "26.78 ± 7.38"
    add("逐 trial RMSE 均值（校正后）", PAPER_AB06["gbm_trial_rmse_mean"], m["trial_rmse_mean_gbm"])
    add("逐 trial RMSE SD（校正后）", PAPER_AB06["gbm_trial_rmse_sd"], m["trial_rmse_sd_gbm"])
    # within-trial ICC(2,1)
    add("mean within-trial ICC(2,1)（校正后）", PAPER_AB06["gbm_icc21_mean"], m["icc21_mean_gbm"])
    add("within-trial ICC(2,1) SD（校正后）", PAPER_AB06["gbm_icc21_sd"], m["icc21_sd_gbm"])
    # pooled r —— 两种口径都检查（论文表 2 的 0.226 实为逐 trial 均值）
    add("mean of per-trial r（校正后；表 2 的 0.226）", PAPER_AB06["gbm_trial_r_mean"],
        m["trial_r_mean_gbm"])
    add("per-trial r 的 SD（校正后；表 2 的 0.208）", PAPER_AB06["gbm_trial_r_sd"],
        m["trial_r_sd_gbm"])
    add("pooled frame-level r（校正后；真池化 0.1358）", PAPER_AB06["gbm_pooled_r"],
        m["pooled_r_gbm"])
    # 物理基线
    add("pooled frame-level RMSE（未校正）", PAPER_AB06["phys_pooled_rmse"], m["pooled_rmse_phys"])
    add("逐 trial RMSE 均值（未校正）", PAPER_AB06["phys_trial_rmse_mean"], m["trial_rmse_mean_phys"])
    add("逐 trial RMSE SD（未校正）", PAPER_AB06["phys_trial_rmse_sd"], m["trial_rmse_sd_phys"])
    add("mean of per-trial r（未校正；表 2 的 0.283）", PAPER_AB06["phys_trial_r_mean"],
        m["trial_r_mean_phys"])
    add("pooled frame-level r（未校正；真池化 0.0845）", PAPER_AB06["phys_pooled_r"],
        m["pooled_r_phys"])
    # 常数预测器
    add("常数预测器 pooled RMSE", PAPER_AB06["const_rmse"], m["const_rmse"])

    # (d) 论文口径的 0.2%：由 verify_affine_02pct.py 复现（若已运行）
    if affine_check and affine_check.get("reproduced"):
        r = affine_check["reproduced"]
        add("两参数仿射 pooled RMSE（论文消融口径）", r["l1_rmse_paper"], r["l1_rmse_measured"])
        add("重训 GBM pooled RMSE（论文消融口径）", r["gbm_rmse_paper"], r["gbm_rmse_measured"])
        d_expected = affine_check.get("paper_delta_pct", 0.2)
        items.append({
            "name": "两参数复现误差（= 0.2% 口径）",
            "expected": d_expected,
            "measured": round(float(r["delta_pct"]), 4),
            "rel_err_pct": None,
            "abs_diff_pp": round(abs(float(r["delta_pct"]) - float(d_expected)), 4),
            "pass": bool(abs(float(r["delta_pct"]) - float(d_expected)) <= 0.1),
            "note": ("论文 0.2% = |22.00 - 21.96| / 21.96，来自 ablation_linear_baseline.py "
                     "（训练帧拟合仿射、重训 GBM 对照 A，留出帧评估）。见 verify_affine_02pct.py。"),
        })
    else:
        items.append({
            "name": "两参数复现误差（= 0.2% 口径）",
            "expected": 0.2, "measured": None, "rel_err_pct": None, "pass": False,
            "note": "未运行 verify_affine_02pct.py 或结果文件缺失",
        })

    all_pass = all(it["pass"] for it in items)
    log("\n" + "=" * 96)
    log("AB06 自校验门禁（容差：相对误差 < 0.5%）")
    log("=" * 96)
    log(f"{'指标':<42}{'期望值':>12}{'实测值':>12}{'相对误差%':>11}{'结果':>8}")
    for it in items:
        exp = it["expected"]
        mea = it["measured"]
        rel = it["rel_err_pct"]
        log(f"{it['name']:<42}{str(exp):>12}{str(mea):>12}"
            f"{('-' if rel is None else f'{rel:.3f}'):>11}{'PASS' if it['pass'] else 'FAIL':>8}")
        if not it["pass"] and it.get("note"):
            log(f"    -> {it['note']}")
    log("-" * 96)
    log(f"门禁结论: {'[PASS] 全部通过' if all_pass else '[FAIL] 存在未通过项'}")
    return {"items": items, "all_pass": bool(all_pass),
            "tolerance_rel_pct": REL_TOL * 100}


# ══════════════════════════════════════════════════════════════════════
#  汇总表
# ══════════════════════════════════════════════════════════════════════
def print_summary(results: dict, log=print):
    log("\n" + "=" * 128)
    log("逐受试者汇总（同一 trial 集内，物理模型 P / GBM 校正 G）")
    log("=" * 128)
    log(f"{'受试者':<8}{'trials':>7}{'frames':>9}"
        f"{'a RMSE pooled P/G':>22}{'b ICC(2,1) mean±SD P/G':>34}"
        f"{'c r pooled P/G':>18}{'r trial-mean P/G':>20}")
    log("-" * 128)
    for sub, r in results.items():
        m = r["metrics"]
        log(f"{sub:<8}{r['n_trials']:>7}{r['n_frames']:>9}"
            f"{m['pooled_rmse_phys']:>10.2f}/{m['pooled_rmse_gbm']:<10.2f}"
            f"{m['icc21_mean_phys']:>11.3f}±{m['icc21_sd_phys']:<5.3f}"
            f"/{m['icc21_mean_gbm']:>7.3f}±{m['icc21_sd_gbm']:<5.3f}"
            f"{m['pooled_r_phys']:>9.3f}/{m['pooled_r_gbm']:<8.3f}"
            f"{m['trial_r_mean_phys']:>10.3f}/{m['trial_r_mean_gbm']:<9.3f}")
    log("-" * 128)
    log("注：c 列为真·池化帧级 r；末列为逐 trial r 的均值——论文表 2 的 0.283/0.226 属于后者。")
    log("\n" + "=" * 128)
    log("(d) 两参数 OLS 复现误差 与 (e) 常数预测器（以及振幅压缩诊断）")
    log("=" * 128)
    log(f"{'受试者':<8}{'affine a':>10}{'affine b':>10}"
        f"{'D1 精度差%':>12}{'D1 trial中位%':>14}"
        f"{'D2 输出差%':>12}{'affine RMSE':>12}{'const RMSE':>11}"
        f"{'斜率中位 P/G':>16}")
    log("-" * 128)
    for sub, r in results.items():
        m = r["metrics"]
        log(f"{sub:<8}{m['affine_a']:>10.4f}{m['affine_b']:>10.2f}"
            f"{m['d1_affine_vs_gbm_rmse_pct']:>12.2f}{m['d1_trial_median_pct']:>14.2f}"
            f"{m['d2_output_distance_pct_of_gbm_rmse']:>12.1f}"
            f"{m['pooled_rmse_affine']:>12.2f}{m['const_rmse']:>11.2f}"
            f"{m['ols_slope_median_phys']:>8.3f}/{m['ols_slope_median_gbm']:<7.3f}")
    log("-" * 128)
    log("D1 = (RMSE_affine - RMSE_GBM)/RMSE_GBM × 100（论文 0.2% 属于此口径，"
        "但需用消融的\"训练帧拟合 + 重训 GBM\"协议，见 verify_affine_02pct.py）")
    log("D2 = RMSE(affine_out - GBM_out)/RMSE(GBM_out vs reference) × 100（本任务描述的字面口径）")
    log("斜率中位 = 逐 trial OLS(est ~ reference) 斜率的中位数（1.0 = 振幅无压缩）")


# ══════════════════════════════════════════════════════════════════════
#  main
# ══════════════════════════════════════════════════════════════════════
class _Tee:
    """把 stdout 同时写进 UTF-8 日志文件（控制台仍按本地编码输出）。"""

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


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="逐受试者评估：物理模型 vs GBM 校正（复用 run_final_analysis.py 口径）")
    ap.add_argument("--subjects", nargs="+", default=ALL_SUBJECTS,
                    help=f"受试者列表（默认 {ALL_SUBJECTS}）")
    ap.add_argument("--model", default=str(DEFAULT_MODEL),
                    help="GBM 校正模型路径（默认 core/models/gbm_correction_heldout.pkl）")
    ap.add_argument("--params", choices=["subject", "ab06"], default="subject",
                    help="人体测量参数来源：subject=受试者自身 mass/height；ab06=全部用 AB06 参数")
    ap.add_argument("--splits", nargs="+", default=LEVEL_GROUND_SPLITS,
                    help=f"level-ground split 后缀（默认 {LEVEL_GROUND_SPLITS}）")
    ap.add_argument("--age", type=int, default=None,
                    help=f"新受试者年龄假设（数据未保留；默认 {ASSUMED_AGE}）")
    ap.add_argument("--gender", default=None,
                    help=f"新受试者性别假设（数据未保留；默认 {ASSUMED_GENDER}，AB07 回退为 女）")
    ap.add_argument("--out", default=None, help="输出 JSON 路径")
    ap.add_argument("--log", default=None, help="UTF-8 文本日志路径（默认与 JSON 同目录）")
    ap.add_argument("--force", action="store_true", help="自校验失败时仍继续跑其他受试者")
    ap.add_argument("--no-gate", action="store_true", help="不做 AB06 自校验门禁")
    args = ap.parse_args(argv)

    model_path = Path(args.model)
    if not model_path.exists():
        print(f"[FAIL] 模型不存在: {model_path}")
        return 1
    out_path = Path(args.out) if args.out else (
        DEFAULT_OUT if args.params == "subject" else OUT_AB06PARAMS)
    subjects = [s.upper() for s in args.subjects]

    tee = None
    if args.log is not False:
        log_path = Path(args.log) if args.log else out_path.with_suffix(".log")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        tee = _Tee(log_path)
        sys.stdout = tee

    affine_check = None
    if AFFINE_CHECK_JSON.exists():
        with open(AFFINE_CHECK_JSON, "r", encoding="utf-8") as f:
            affine_check = json.load(f)

    print("=" * 96)
    print("逐受试者评估 — 复用 run_final_analysis.py 的物理引擎与指标口径")
    print("=" * 96)
    print(f"模型        : {model_path}")
    print(f"受试者      : {subjects}")
    print(f"splits      : {[f'{s}_{sp}' for s in subjects for sp in args.splits]}")
    print(f"参数化      : {args.params}")
    print(f"age/gender  : {args.age if args.age is not None else ASSUMED_AGE} / "
          f"{args.gender if args.gender is not None else ASSUMED_GENDER}"
          f" (仅 params=subject 时生效；AB07 性别回退为 女)")
    print(f"过滤        : peak |reference knee moment| < {TORQUE_PEAK_THRESH:.0f} N·m")
    print(f"输出        : {out_path}")

    out = {
        "meta": {
            "script": "experiments/evaluate_all_subjects.py",
            "created": datetime.now().isoformat(timespec="seconds"),
            "model": str(model_path),
            "model_note": "gbm_correction_heldout.pkl — 只在 AB06 split2-4 上训练，"
                          "本脚本不重训、不微调、不调参",
            "subjects": subjects,
            "splits": args.splits,
            "params_mode": args.params,
            "filters": {"max_peak_knee_moment_Nm": TORQUE_PEAK_THRESH,
                        "frame_mask": "~isnan(est) & ~isnan(gt) & (gt != 0)"},
            "age_gender_assumption": {
                "age": args.age if args.age is not None else ASSUMED_AGE,
                "gender": args.gender if args.gender is not None
                          else f"默认 {ASSUMED_GENDER}（AB07 回退为 女）",
                "reason": "subject_info.json 仅含 mass/height（age=-1），年龄/性别未在提取产物中保留",
                "effect": "仅通过 ExtendedCorrectionModel 影响 torq_max 与 GBM 校正的截断上限"
                          "（AB06/男/28: corr=1.0, clip=-93.5 N·m；女/28: corr=0.8452）",
            },
            "reference_code": ["experiments/run_final_analysis.py (物理/指标口径)",
                               "experiments/ablation_engine_features.py (常数预测器口径)"],
            "d_metric_definition": {
                "D1": "(RMSE_affine - RMSE_GBM)/RMSE_GBM×100 — 论文 0.2% 的所属口径",
                "D2": "RMSE(affine_out - GBM_out)/RMSE(GBM_out vs ref)×100 — 字面口径",
                "paper_0.2pct_protocol": "训练帧拟合仿射 + 同训练子集重训 GBM 对照 A，"
                                         "留出帧评估；由 verify_affine_02pct.py 复现",
            },
            "metric_definition_finding": {
                "issue": ("论文表 2 / 摘要中 'pooled frame-level Pearson r' 一行的 "
                          "0.283（未校正）/ 0.226（校正后）实为**逐 trial r 的均值**；"
                          "真正的池化帧级 r 为 0.0845 / 0.1358。"),
                "evidence": [
                    "run_final_analysis.py 的 'r = 0.226 ± 0.208' 来自 arr_r（逐 trial r 数组的均值）",
                    "ablation_engine_features.py:293 把 0.1358 标注为论文的 pooled r",
                    "本脚本同时输出 pooled_r 与 trial_r_mean，两者分别复现 0.1358 与 0.226",
                ],
                "handling": "门禁对两种口径分别设项；未修改任何已发表文件，也未改动任何数字。",
            },
        },
        "self_check_AB06": None,
        "subjects": {},
    }

    results = {}
    # ── 先跑 AB06（若在列表中）并过门禁 ──
    order = subjects[:]
    if "AB06" in order:
        order.remove("AB06")
        order = ["AB06"] + order

    for sub in order:
        res = evaluate_subject(sub, model_path, args.params, args.splits,
                               age=args.age, gender=args.gender)
        results[sub] = res
        out["subjects"][sub] = res

        if sub == "AB06" and not args.no_gate:
            gate = self_check_ab06(res, affine_check)
            out["self_check_AB06"] = gate
            if not gate["all_pass"] and not args.force:
                print_summary(results)
                out["status"] = "AB06_SELF_CHECK_FAILED"
                out_path.parent.mkdir(parents=True, exist_ok=True)
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(out, f, indent=2, ensure_ascii=False)
                print(f"\n[FAIL] 自校验未通过 —— 已停止，未运行其他受试者。")
                print(f"   结果（含失败明细）已写入: {out_path}")
                print("   排查建议：核对外部数据是否被更新、模型是否被替换、"
                      "engine 版本是否变动（git log core/biomech_engine.py）")
                if tee is not None:
                    sys.stdout = tee._out
                    tee.close()
                return 2

    out["status"] = "OK"

    # ── 新受试者 vs AB06 对照 ──
    if "AB06" in results:
        ref = results["AB06"]["metrics"]
        cmp_rows = []
        for sub, r in results.items():
            m = r["metrics"]
            cmp_rows.append({
                "subject": sub, "n_trials": r["n_trials"], "n_frames": r["n_frames"],
                "pooled_rmse_phys": m["pooled_rmse_phys"],
                "pooled_rmse_gbm": m["pooled_rmse_gbm"],
                "d_rmse_gbm_vs_ab06_pct": round(
                    100.0 * (m["pooled_rmse_gbm"] - ref["pooled_rmse_gbm"]) / ref["pooled_rmse_gbm"], 2),
                "icc21_mean_phys": m["icc21_mean_phys"],
                "icc21_mean_gbm": m["icc21_mean_gbm"],
                "pooled_r_phys": m["pooled_r_phys"],
                "pooled_r_gbm": m["pooled_r_gbm"],
                "d1_affine_vs_gbm_rmse_pct": m["d1_affine_vs_gbm_rmse_pct"],
                "d2_output_distance_pct_of_gbm_rmse": m["d2_output_distance_pct_of_gbm_rmse"],
                "const_rmse": m["const_rmse"],
            })
        out["comparison_table"] = cmp_rows

    print_summary(results)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\n[保存] → {out_path}")
    if tee is not None:
        print(f"[日志] → {Path(args.log) if args.log else out_path.with_suffix('.log')}")
        sys.stdout = tee._out
        tee.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
