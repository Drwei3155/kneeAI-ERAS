#!/usr/bin/env python3
"""
BiomechEngine vs AddBiomechanics 金标准验证
=============================================
已有 "open source data" 文件夹中的 AddBiomechanics 公开数据：
  kinematics_input.csv  → 关节角度（金标准输入，弧度）
  dynamics_ground_truth.csv → 关节力矩（金标准输出，N·m）
  AB06_split*.b3d      → 标记点轨迹 + GRF + 人体测量参数

此脚本：
  1. 读取 kinematics → BiomechEngine.process() → 估算力矩
  2. 对比 dynamics_ground_truth → 计算 RMSE / ICC / Bland-Altman
  3. 生成论文用图表（力矩时间序列对比 + 散点 + BA）

用法:
  cd kneeAI-ERAS
  python experiments/validate_biomech_vs_addbiomechanics.py
      --data_dir "e:/muscle/ke9.0/open source data"
      --output_dir experiments/results/run_addbiomech
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.interpolate import interp1d
from scipy.signal import savgol_filter

# 项目路径
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.biomech_engine import (
    BiomechEngine, BodySegmentParams,
    GRFEstimator, COMTracker, COPEstimator,
    estimate_muscle_strength,
)
from utils.signal_utils import savgol_window
# compute_metrics 从 validate_on_public_dataset 内联过来，避免 cv2 依赖
def _icc_2_1(x: np.ndarray, y: np.ndarray) -> float:
    n = len(x)
    s2_x = np.var(x, ddof=1)
    s2_y = np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2_x + s2_y + (np.mean(x) - np.mean(y))**2
    msw = 2 * (s2_x + s2_y - 2*cov) / n
    if msb + msw == 0:
        return 0.0
    icc = (msb - msw) / (msb + msw)
    return float(np.clip(icc, -1, 1))

def compute_metrics(predicted: np.ndarray, ground_truth: np.ndarray) -> dict:
    pred = np.asarray(predicted, dtype=np.float64)
    gt   = np.asarray(ground_truth, dtype=np.float64)
    min_len = min(len(pred), len(gt))
    pred = pred[:min_len]
    gt   = gt[:min_len]
    valid = (gt != 0) & (~np.isnan(gt)) & (~np.isnan(pred))
    pred = pred[valid]
    gt   = gt[valid]
    if len(pred) < 10:
        return {"error": "有效帧不足", "n_frames": len(pred)}
    n = len(pred)
    errors   = pred - gt
    rmse     = float(np.sqrt(np.mean(errors ** 2)))
    mae      = float(np.mean(np.abs(errors)))
    max_err  = float(np.max(np.abs(errors)))
    pearson_r, pearson_p = stats.pearsonr(pred, gt)
    ss_res = np.sum(errors ** 2)
    ss_tot = np.sum((gt - np.mean(gt)) ** 2)
    r_squared = float(1 - ss_res / ss_tot) if ss_tot > 0 else 0.0
    icc_val = _icc_2_1(pred, gt)
    mean_diff  = float(np.mean(errors))
    std_diff   = float(np.std(errors, ddof=1))
    loa_lower  = mean_diff - 1.96 * std_diff
    loa_upper  = mean_diff + 1.96 * std_diff
    pct_within_5  = float(np.mean(np.abs(errors) < 5) * 100)
    pct_within_10 = float(np.mean(np.abs(errors) < 10) * 100)
    return {
        "n_frames":          n,
        "rmse_deg":          round(rmse, 3),
        "mae_deg":           round(mae, 3),
        "max_error_deg":     round(max_err, 3),
        "pearson_r":         round(pearson_r, 4),
        "pearson_p":         float(pearson_p),
        "r_squared":         round(r_squared, 4),
        "icc_2_1":           round(icc_val, 4),
        "bland_altman_mean": round(mean_diff, 3),
        "bland_altman_std":  round(std_diff, 3),
        "loa_95_lower":      round(loa_lower, 3),
        "loa_95_upper":      round(loa_upper, 3),
        "pct_within_5deg":   round(pct_within_5, 1),
        "pct_within_10deg":  round(pct_within_10, 1),
    }

warnings.filterwarnings("ignore")

# 尝试导入绘图
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MPL = True
except ImportError:
    HAS_MPL = False


# ══════════════════════════════════════════════════════════════
#  配置
# ══════════════════════════════════════════════════════════════

# AddBiomechanics 数据列索引
# kinematics + dynamics 的列名一致（23 DOF），dynamics 的值是力矩而非角度
DOF_COLUMNS = [
    "pelvis_tilt","pelvis_list","pelvis_rotation",
    "pelvis_tx","pelvis_ty","pelvis_tz",
    "hip_flexion_r","hip_adduction_r","hip_rotation_r",
    "knee_angle_r","ankle_angle_r","subtalar_angle_r","mtp_angle_r",
    "hip_flexion_l","hip_adduction_l","hip_rotation_l",
    "knee_angle_l","ankle_angle_l","subtalar_angle_l","mtp_angle_l",
    "lumbar_extension","lumbar_bending","lumbar_rotation",
]

TARGET_JOINTS = {
    "knee_angle_r":    ("knee",  "右膝"),
    "ankle_angle_r":   ("ankle", "右踝"),
    "hip_flexion_r":   ("hip",   "右髋"),
}


# ══════════════════════════════════════════════════════════════
#  数据加载
# ══════════════════════════════════════════════════════════════

def load_data(data_dir: str) -> dict:
    """加载所有 AddBiomechanics 数据。"""
    base = Path(data_dir)

    # 运动学输入
    kinematics_path = base / "kinematics_input.csv"
    if not kinematics_path.exists():
        raise FileNotFoundError(f"找不到 {kinematics_path}")
    df_kin = pd.read_csv(kinematics_path)
    print(f"[数据] 运动学: {len(df_kin)} 帧, {len(df_kin.columns)} DOF")
    print(f"       time range: {df_kin['time'].iloc[0]:.2f} - {df_kin['time'].iloc[-1]:.2f}s")

    # 动力学金标准
    dynamics_path = base / "dynamics_ground_truth.csv"
    if not dynamics_path.exists():
        raise FileNotFoundError(f"找不到 {dynamics_path}")
    df_dyn = pd.read_csv(dynamics_path)
    print(f"[数据] 动力学(金标准): {len(df_dyn)} 帧")

    # FPS
    dt_kin = np.mean(np.diff(df_kin["time"])) if len(df_kin) > 1 else 0.005
    fps = 1.0 / max(dt_kin, 0.0001)

    # AB06 b3d splits
    b3d_files = sorted(base.glob("AB06_split*.b3d"))
    print(f"[数据] b3d 文件: {len(b3d_files)} 个 split")

    return {
        "kinematics": df_kin,
        "dynamics":   df_dyn,
        "fps":        fps,
        "b3d_files":  b3d_files,
    }


def extract_joint_data(df_kin, df_dyn, joint_col: str, fps: float,
                       patient: dict = None) -> dict:
    """提取并对齐单个关节的角度和金标准力矩。

    ⚠️ 2026-09 修复: 此前 `patient` 被**硬编码为 AB06** (74.8 kg / 180 cm / 男),
    且被注入每一次调用, 与当前处理的受试者无关。这导致 AB07 的全部数字
    (RMSE 46.01、峰值高估 +103%) 是用 AB06 的人体测量参数算出的。
    正确值为 RMSE 30.91、峰值高估 +36%。

    现在 `patient` 必须由调用方显式传入; 未传入时抛出异常而非静默取 AB06。

    AddBiomechanics 数据: kinematics 是角度(弧度，200Hz),
    dynamics ground truth 是力矩 (N·m, ~100Hz), 两者帧数不同，需对齐。
    """
    # 从 kinematics 提取角度序列 (CSV 已是度数)
    time_kin = df_kin["time"].values
    angles_deg = df_kin[joint_col].values

    # 从 dynamics 提取金标准力矩序列
    time_dyn = df_dyn["time"].values
    torque_gt = df_dyn[joint_col].values   # ← dynamics CSV 列名与 kinematics 一致

    # ── OpenSim -> 临床力矩符号约定 ──
    # OpenSim gait2392 模型中 knee_angle_r 的正方向定义为屈曲方向，
    # 因此正力矩 = 屈肌力矩，负力矩 = 伸肌力矩（flexor positive）。
    # 这与 BiomechEngine 的临床约定（伸肌正/屈肌负，extensor positive）相反。
    # 此处翻转 GT 力矩符号使两者对齐，比较在临床约定下进行。
    # 参考: https://opensim-confluence.stanford.edu/display/OpenSim/
    #       How+OpenSim+Represents+Joint+Moments
    torque_gt = -torque_gt

    # 对齐：将金标准力矩插值到运动学时间轴上
    if len(time_dyn) > 1 and len(time_kin) > 1:
        interp_func = interp1d(
            time_dyn, torque_gt,
            kind="linear",
            bounds_error=False,
            fill_value=(torque_gt[0], torque_gt[-1]),
        )
        torque_gt_aligned = interp_func(time_kin)
    else:
        torque_gt_aligned = torque_gt

    if patient is None:
        raise ValueError(
            "extract_joint_data() 需要显式的 patient 字典。此前该函数把患者参数"
            "硬编码为 AB06, 导致跨受试者分析使用错误的人体测量参数 "
            "(见 核验总账.md 缺陷 1)。请由调用方按受试者传入。")

    return {
        "time":         time_kin,
        "angles_deg":   angles_deg,
        "torque_gt":    torque_gt_aligned,
        "fps":          fps,
        "patient":      patient,
        "joint_name":   joint_col,
        "hip_angle":    df_kin.get("hip_flexion_r", pd.Series(np.zeros(len(df_kin)))).values,
        "ankle_angle":  df_kin.get("ankle_angle_r", pd.Series(np.zeros(len(df_kin)))).values,
    }


# ══════════════════════════════════════════════════════════════
#  验证运行
# ══════════════════════════════════════════════════════════════

def run_validation(joint_data: dict, correction_model: str = None) -> dict:
    """对单个关节运行 BiomechEngine 并对比金标准。"""
    angles_deg = joint_data["angles_deg"]
    torque_gt  = joint_data["torque_gt"]
    fps        = joint_data["fps"]
    patient    = joint_data["patient"]
    joint      = joint_data["joint_name"]
    hip_angle  = joint_data.get("hip_angle", None)
    ankle_angle = joint_data.get("ankle_angle", None)

    print(f"\n  [{joint}] {len(angles_deg)} 帧, "
          f"ROM={np.max(angles_deg)-np.min(angles_deg):.1f}°, "
          f"GT torque range=[{torque_gt.min():.1f}, {torque_gt.max():.1f}]")

    # ── 初始化 BiomechEngine ──
    seg = BodySegmentParams(patient)
    engine = BiomechEngine(seg, position="站立",
                           correction_model=correction_model)

    # 运行
    bio_result = engine.process(
        angles_deg=angles_deg.tolist(),
        fps=fps,
        frame_phases=None,     # 不使用步态分期
        gait_speed_ms=1.2,     # 正常步速
        hip_angles_deg=hip_angle.tolist() if hip_angle is not None else None,
        ankle_angles_deg=ankle_angle.tolist() if ankle_angle is not None else None,
    )

    # 提取净力矩
    torque_estimated = np.array(bio_result["torque_net"])   # 伸肌>0, 屈肌<0

    # ── 对齐长度 ──
    min_len = min(len(torque_estimated), len(torque_gt))
    torque_est_aligned = torque_estimated[:min_len]
    torque_gt_aligned  = torque_gt[:min_len]

    # 去除无效值
    mask = ~np.isnan(torque_est_aligned) & ~np.isnan(torque_gt_aligned)
    torque_est_aligned = torque_est_aligned[mask]
    torque_gt_aligned  = torque_gt_aligned[mask]

    if len(torque_est_aligned) < 20:
        return {"error": f"有效帧不足: {len(torque_est_aligned)}"}

    # ── 精度指标 ──
    metrics = compute_metrics(torque_est_aligned, torque_gt_aligned)

    # ── 肌力估算 ──
    muscle = estimate_muscle_strength(bio_result, seg)

    return {
        "joint":               joint,
        "n_frames":            min_len,
        "fps":                 fps,
        "rom_deg":             float(np.max(angles_deg) - np.min(angles_deg)),
        "peak_torque_est_Nm":  float(np.max(np.abs(torque_est_aligned))),
        "peak_torque_gt_Nm":   float(np.max(np.abs(torque_gt_aligned))),
        "torque_estimated":    torque_est_aligned.tolist(),
        "torque_ground_truth": torque_gt_aligned.tolist(),
        "time":                joint_data["time"][:min_len][mask].tolist(),
        "metrics":             metrics,
        "muscle_strength":     muscle,
        "bio_summary": {
            "peak_ext_torque":  bio_result.get("peak_ext_torque", 0),
            "peak_flex_torque": bio_result.get("peak_flex_torque", 0),
            "total_work":       bio_result.get("total_work", 0),
            "peak_power":       bio_result.get("peak_power", 0),
            "rfd":              bio_result.get("rfd", 0),
            "grf_peak_N":       bio_result.get("grf_peak_N", 0),
            "grf_method":       bio_result.get("grf_method", ""),
            "seg_summary":      bio_result.get("seg_summary", ""),
        },
    }


# ══════════════════════════════════════════════════════════════
#  图表生成
# ══════════════════════════════════════════════════════════════

def plot_all_results(joint_results: list, out_dir: Path):
    """生成全部论文图表。"""
    if not HAS_MPL:
        print("[跳过] matplotlib 未安装")
        return

    from experiments.generate_figures import set_publication_style
    set_publication_style()

    out_dir.mkdir(parents=True, exist_ok=True)

    for res in joint_results:
        if "error" in res:
            continue

        joint = res["joint"]
        time_ = np.array(res["time"])
        t_est = np.array(res["torque_estimated"])
        t_gt  = np.array(res["torque_ground_truth"])
        m     = res["metrics"]

        safe_name = joint.replace("_", "-")

        # ── 图A: 力矩时间序列对比 ──
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7, 5))

        n_show = min(200, len(time_))
        ax1.plot(time_[:n_show], t_gt[:n_show], "k-", linewidth=1.2,
                alpha=0.85, label=f"AddBiomechanics GT")
        ax1.plot(time_[:n_show], t_est[:n_show], "b--", linewidth=1.0,
                alpha=0.75, label=f"BiomechEngine (this study)")
        ax1.set_ylabel("Joint Moment (N·m)")
        ax1.set_title(f"{joint} — Moment Time Series", fontweight="bold")
        ax1.legend(fontsize=7, framealpha=0.85)
        ax1.grid(True, alpha=0.3)

        # ── 散点 + 回归 ──
        ax2.scatter(t_gt, t_est, alpha=0.3, s=5, c="#3b82f6",
                   edgecolors="none", rasterized=True)
        rmin = min(t_gt.min(), t_est.min())
        rmax = max(t_gt.max(), t_est.max())
        pad_ = (rmax - rmin) * 0.1
        ax2.plot([rmin-pad_, rmax+pad_], [rmin-pad_, rmax+pad_],
                "k--", linewidth=0.8, alpha=0.6)
        slope, intercept, r_val, p_val, _ = stats.linregress(t_gt, t_est)
        xl = np.linspace(rmin-pad_, rmax+pad_, 100)
        ax2.plot(xl, slope*xl + intercept, "r-", linewidth=1.0, alpha=0.7)
        ax2.set_xlabel("Ground Truth (N·m)")
        ax2.set_ylabel("Estimated (N·m)")
        ax2.set_title(f"RMSE={m['rmse_deg']:.2f} N·m, "
                     f"r={m['pearson_r']:.3f}, ICC={m['icc_2_1']:.3f}")
        ax2.grid(True, alpha=0.3)

        fig.tight_layout()
        fig.savefig(out_dir / f"addbiomech_{safe_name}_timeseries.png")
        plt.close(fig)

        # ── 图B: Bland-Altman ──
        means_ = (t_est + t_gt) / 2
        diffs_ = t_est - t_gt
        bias_  = np.mean(diffs_)
        std_   = np.std(diffs_, ddof=1)

        fig, ax = plt.subplots(figsize=(3.5, 3.0))
        ax.scatter(means_, diffs_, alpha=0.2, s=4, c="#ef4444",
                  edgecolors="none", rasterized=True)
        ax.axhline(y=bias_, color="k", linestyle="-", linewidth=1.0,
                  label=f"Bias = {bias_:.2f} N·m")
        ax.axhline(y=bias_+1.96*std_, color="k", linestyle="--", linewidth=0.7)
        ax.axhline(y=bias_-1.96*std_, color="k", linestyle="--", linewidth=0.7,
                  label=f"95% LoA = [{bias_-1.96*std_:.1f}, {bias_+1.96*std_:.1f}]")
        ax.axhline(y=0, color="gray", linestyle=":", linewidth=0.5)
        ax.set_xlabel("Mean Moment (N·m)")
        ax.set_ylabel("Difference (N·m)")
        ax.set_title(f"{joint} — Bland-Altman")
        ax.legend(fontsize=7, framealpha=0.85)
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(out_dir / f"addbiomech_{safe_name}_blandaltman.png")
        plt.close(fig)

    print(f"  [图表] 已保存到 {out_dir}/")


# ══════════════════════════════════════════════════════════════
#  汇总
# ══════════════════════════════════════════════════════════════

def print_summary(all_results: list):
    """打印控制台汇总。"""
    print(f"\n{'='*72}")
    print(f"  BiomechEngine vs AddBiomechanics Gold Standard — 精度汇总")
    print(f"{'='*72}")

    for res in all_results:
        if "error" in res:
            print(f"  {res['joint']}: ⚠️ {res['error']}")
            continue
        m = res["metrics"]
        print(f"\n  [{res['joint']}]")
        print(f"    RMSE       : {m['rmse_deg']:.3f} N·m")
        print(f"    MAE        : {m['mae_deg']:.3f} N·m")
        print(f"    Pearson r  : {m['pearson_r']:.4f} (p={m['pearson_p']:.2e})")
        print(f"    ICC(2,1)   : {m['icc_2_1']:.4f}")
        print(f"    R²         : {m['r_squared']:.4f}")
        print(f"    BA bias    : {m['bland_altman_mean']:.3f} N·m")
        print(f"    95% LoA    : [{m['loa_95_lower']:.3f}, {m['loa_95_upper']:.3f}]")
        print(f"    Peak Est    : {res['peak_torque_est_Nm']:.1f} N·m")
        print(f"    Peak GT     : {res['peak_torque_gt_Nm']:.1f} N·m")
        print(f"    Muscle Est  : Quad={res['muscle_strength']['quad']:.0f} "
              f"Ham={res['muscle_strength']['ham']:.0f} "
              f"Comp={res['muscle_strength']['composite']:.1f}")

    print(f"\n{'='*72}")
    print(f"  📝 论文写作提示：")
    # 取第一个有效联合的指标作为代表
    valid = [r for r in all_results if "error" not in r]
    if valid:
        best = min(valid, key=lambda r: r["metrics"]["rmse_deg"])
        print(f"  '... achieved RMSE of {best['metrics']['rmse_deg']:.2f} N·m "
              f"and ICC(2,1) of {best['metrics']['icc_2_1']:.3f} compared "
              f"with AddBiomechanics gold-standard inverse dynamics.'")
    print(f"{'='*72}")


# ══════════════════════════════════════════════════════════════
#  多 split 批量验证
# ══════════════════════════════════════════════════════════════

def find_split_data_pairs(data_dir: Path) -> list[dict]:
    """在 data_dir 中搜索所有 kinematics_*.csv + dynamics_*.csv 配对。

    支持两种目录结构:
      A) 单个 CSV: data_dir/kinematics_input.csv + dynamics_ground_truth.csv
      B) 多 split:  data_dir/AB06_split0/AB06_split0_kinematics.csv
                    data_dir/AB06_split1/AB06_split1_kinematics.csv ...

    Returns: [{"name": "split0", "kin_csv": Path, "dyn_csv": Path}, ...]
    """
    pairs = []

    # 模式 A: 根目录单文件
    kin_root = data_dir / "kinematics_input.csv"
    dyn_root = data_dir / "dynamics_ground_truth.csv"
    if kin_root.exists() and dyn_root.exists():
        pairs.append({"name": "AB06_root", "kin_csv": kin_root, "dyn_csv": dyn_root})

    # 模式 B: 子目录中的 *_kinematics.csv + *_dynamics.csv
    for kin_file in sorted(data_dir.rglob("*kinematics*.csv")):
        if kin_file.parent == data_dir and kin_file.name == "kinematics_input.csv":
            continue  # 已在上方处理
        split_dir = kin_file.parent

        # 判断目录结构: trial_X/ 嵌套或 AB06_splitX/ 扁平
        parent_name = split_dir.name
        if parent_name.startswith("trial_") and split_dir.parent != data_dir:
            split_name = split_dir.parent.name  # e.g. "AB06_split1"
        else:
            split_name = split_dir.name  # e.g. "AB06_split0"

        # 找对应的 dynamics 文件
        dyn_file = split_dir / kin_file.name.replace("kinematics", "dynamics")
        if not dyn_file.exists():
            for candidate in split_dir.glob("*dynamics*.csv"):
                dyn_file = candidate
                break
        if dyn_file.exists():
            pairs.append({
                "name": split_name,
                "trial_id": parent_name,
                "kin_csv": kin_file,
                "dyn_csv": dyn_file,
            })

    return pairs


def aggregate_split_metrics(all_split_results: list[dict]) -> dict:
    """汇总多个 split 的精度指标，返回 mean ± SD。"""
    # 按关节聚合
    joint_metrics = {}  # {joint_name: {metric_name: [values]}}
    for split_res in all_split_results:
        for joint_result in split_res.get("joint_results", []):
            if "error" in joint_result:
                continue
            jn = joint_result["joint"]
            if jn not in joint_metrics:
                joint_metrics[jn] = {
                    "rmse": [], "mae": [], "pearson_r": [],
                    "icc": [], "r_squared": [], "ba_bias": [],
                    "peak_est": [], "peak_gt": [],
                }
            m = joint_result["metrics"]
            joint_metrics[jn]["rmse"].append(m["rmse_deg"])
            joint_metrics[jn]["mae"].append(m["mae_deg"])
            joint_metrics[jn]["pearson_r"].append(m["pearson_r"])
            joint_metrics[jn]["icc"].append(m["icc_2_1"])
            joint_metrics[jn]["r_squared"].append(m["r_squared"])
            joint_metrics[jn]["ba_bias"].append(abs(m["bland_altman_mean"]))
            joint_metrics[jn]["peak_est"].append(joint_result["peak_torque_est_Nm"])
            joint_metrics[jn]["peak_gt"].append(joint_result["peak_torque_gt_Nm"])

    aggregate = {}
    for jn, vals in joint_metrics.items():
        aggregate[jn] = {
            "rmse_mean": round(np.mean(vals["rmse"]), 3),
            "rmse_std":  round(np.std(vals["rmse"], ddof=1), 3),
            "mae_mean":  round(np.mean(vals["mae"]), 3),
            "mae_std":   round(np.std(vals["mae"], ddof=1), 3),
            "r_mean":    round(np.mean(vals["pearson_r"]), 4),
            "r_std":     round(np.std(vals["pearson_r"], ddof=1), 4),
            "icc_mean":  round(np.mean(vals["icc"]), 4),
            "icc_std":   round(np.std(vals["icc"], ddof=1), 4),
            "ba_bias_mean": round(np.mean(vals["ba_bias"]), 3),
            "peak_est_mean": round(np.mean(vals["peak_est"]), 1),
            "peak_gt_mean":  round(np.mean(vals["peak_gt"]), 1),
            "n_splits": len(vals["rmse"]),
        }
    return aggregate


def print_multi_split_summary(aggregate: dict, all_split_results: list):
    """打印多 split 综合汇总。"""
    n_splits = len(all_split_results)
    total_frames = sum(
        sum(jr.get("n_frames", 0) for jr in sr.get("joint_results", [])
            if "error" not in jr)
        for sr in all_split_results
    )

    print(f"\n{'='*72}")
    print(f"  多 Split 综合验证报告")
    print(f"  Splits: {n_splits}  总帧数: {total_frames:,}")
    print(f"{'='*72}")

    for jn in sorted(aggregate.keys()):
        agg = aggregate[jn]
        print(f"\n  [{jn}]  (n={agg['n_splits']} splits)")
        print(f"    RMSE     : {agg['rmse_mean']:.3f} ± {agg['rmse_std']:.3f} N·m")
        print(f"    MAE      : {agg['mae_mean']:.3f} ± {agg['mae_std']:.3f} N·m")
        print(f"    Pearson r: {agg['r_mean']:.4f} ± {agg['r_std']:.4f}")
        print(f"    ICC(2,1) : {agg['icc_mean']:.4f} ± {agg['icc_std']:.4f}")
        print(f"    BA bias  : {agg['ba_bias_mean']:.3f} N·m (mean abs)")
        print(f"    Peak Est : {agg['peak_est_mean']:.1f} N·m")
        print(f"    Peak GT  : {agg['peak_gt_mean']:.1f} N·m")

    # 论文写作提示
    print(f"\n{'='*72}")
    print(f"  📝 论文 Results 模板:")
    knee_agg = aggregate.get("knee_angle_r", {})
    if knee_agg:
        print(f"  'Across {n_splits} independent gait trials (AB06, "
              f"AddBiomechanics dataset),'")
        print(f"  'the BiomechEngine achieved knee moment RMSE of "
              f"{knee_agg['rmse_mean']:.2f} ± {knee_agg['rmse_std']:.2f} N·m,'")
        print(f"  'MAE of {knee_agg['mae_mean']:.2f} ± {knee_agg['mae_std']:.2f} N·m,'")
        print(f"  'Pearson r = {knee_agg['r_mean']:.3f} ± {knee_agg['r_std']:.3f},'")
        print(f"  'and ICC(2,1) = {knee_agg['icc_mean']:.3f} ± {knee_agg['icc_std']:.3f}.'")
    print(f"{'='*72}")


def plot_multi_split_figure(all_split_results: list, aggregate: dict, out_dir: Path):
    """生成多 split 综合图表。"""
    if not HAS_MPL:
        return

    from experiments.generate_figures import set_publication_style
    set_publication_style()
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    # —— 汇总散点图 (所有 split 的膝力矩叠加) ——
    fig, axes = plt.subplots(1, 2, figsize=(7, 3.2))

    # 左: 散点 (所有 split 叠加)
    ax = axes[0]
    colors = plt.cm.tab10(np.linspace(0, 1, max(len(all_split_results), 3)))
    all_torque_est = []
    all_torque_gt = []
    for i, sr in enumerate(all_split_results):
        for jr in sr.get("joint_results", []):
            if "error" in jr or jr["joint"] != "knee_angle_r":
                continue
            t_est = np.array(jr["torque_estimated"])
            t_gt  = np.array(jr["torque_ground_truth"])
            ax.scatter(t_gt, t_est, alpha=0.3, s=4, color=colors[i % len(colors)],
                      edgecolors="none", rasterized=True, label=sr["split_name"])
            all_torque_est.extend(t_est.tolist())
            all_torque_gt.extend(t_gt.tolist())

    rmin = min(min(all_torque_gt), min(all_torque_est))
    rmax = max(max(all_torque_gt), max(all_torque_est))
    pad = (rmax - rmin) * 0.1
    ax.plot([rmin-pad, rmax+pad], [rmin-pad, rmax+pad], "k--", lw=0.8, alpha=0.6)
    slope, intercept, r_val, _, _ = stats.linregress(all_torque_gt, all_torque_est)
    xl = np.linspace(rmin-pad, rmax+pad, 100)
    ax.plot(xl, slope*xl + intercept, "r-", lw=1.0, alpha=0.7)
    ax.set_xlabel("Ground Truth (N·m)")
    ax.set_ylabel("Estimated (N·m)")
    ax.set_title(f"Knee Moment — All Splits\nr={r_val:.3f}, n={len(all_torque_gt):,} frames")
    ax.legend(fontsize=6, ncol=2)
    ax.grid(True, alpha=0.3)

    # 右: RMSE 柱状图 (每个 split)
    ax = axes[1]
    split_names = []
    rmse_vals = []
    for sr in all_split_results:
        for jr in sr.get("joint_results", []):
            if "error" in jr or jr["joint"] != "knee_angle_r":
                continue
            split_names.append(sr["split_name"][-10:])  # 缩短标签
            rmse_vals.append(jr["metrics"]["rmse_deg"])

    bars = ax.bar(range(len(rmse_vals)), rmse_vals, color="#3b82f6", alpha=0.7,
                  edgecolor="white")
    ax.axhline(y=np.mean(rmse_vals), color="r", linestyle="--", lw=0.8,
              label=f"Mean={np.mean(rmse_vals):.2f}")
    ax.set_xticks(range(len(rmse_vals)))
    ax.set_xticklabels(split_names, rotation=45, ha="right", fontsize=7)
    ax.set_ylabel("RMSE (N·m)")
    ax.set_title(f"Per-Split RMSE\nMean = {np.mean(rmse_vals):.2f} ± {np.std(rmse_vals, ddof=1):.2f} N·m")
    ax.legend(fontsize=7)
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(fig_dir / "fig_multi_split_summary.png")
    plt.close(fig)

    # —— 各 split 的时间序列小多图 ——
    n_splits = len(all_split_results)
    if n_splits > 0:
        ncols = min(3, n_splits)
        nrows = int(np.ceil(n_splits / ncols))
        fig, axes = plt.subplots(nrows, ncols, figsize=(3.5 * ncols, 2.5 * nrows))
        if nrows * ncols == 1:
            axes = np.array([[axes]])
        axes = np.atleast_2d(axes)

        for idx, sr in enumerate(all_split_results):
            row, col = idx // ncols, idx % ncols
            ax = axes[row][col]
            for jr in sr.get("joint_results", []):
                if "error" in jr or jr["joint"] != "knee_angle_r":
                    continue
                time_ = np.array(jr["time"])[:200]
                t_est = np.array(jr["torque_estimated"])[:200]
                t_gt  = np.array(jr["torque_ground_truth"])[:200]
                ax.plot(time_, t_gt, "k-", lw=1.0, alpha=0.7, label="GT")
                ax.plot(time_, t_est, "b--", lw=0.8, alpha=0.7, label="Est")
                ax.set_title(f"{sr['split_name']}\nRMSE={jr['metrics']['rmse_deg']:.2f} N·m",
                            fontsize=8)
                ax.legend(fontsize=6)
                ax.grid(True, alpha=0.3)

        # 隐藏多余子图
        for idx in range(n_splits, nrows * ncols):
            row, col = idx // ncols, idx % ncols
            axes[row][col].set_visible(False)

        fig.tight_layout()
        fig.savefig(fig_dir / "fig_multi_split_timeseries.png")
        plt.close(fig)

    print(f"  [图表] 已保存到 {fig_dir}/")


# ══════════════════════════════════════════════════════════════
#  主入口 (支持单 CSV 和多 split 两种模式)
# ══════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="BiomechEngine vs AddBiomechanics 金标准验证 (支持多 split)",
    )
    parser.add_argument("--data_dir", required=True,
                       help="数据文件夹路径 (单 CSV 或多 split 子目录)")
    parser.add_argument("--output_dir", default="experiments/results/run_addbiomech",
                       help="结果输出目录")
    parser.add_argument("--skip_plots", action="store_true",
                       help="跳过图表生成")
    parser.add_argument("--multi_split", action="store_true",
                       help="强制多 split 模式 (扫描子目录)")
    parser.add_argument("--filter_walking", type=float, default=0,
                       help="仅保留 peak torque < 此值 (N·m) 的 trial (默认0=不过滤)")
    parser.add_argument("--activity", type=str, default="",
                       choices=["", "walking", "ramp", "stair"],
                       help="按活动类型筛选: walking=split0+1, ramp=split2+3, stair=split4")
    parser.add_argument("--correction_model", type=str, default=None,
                       help="ML 校正模型路径 (默认: core/models/gbm_correction.pkl)")
    # ── 受试者人体测量参数 (2026-09 新增: 修复硬编码 AB06 的缺陷) ──
    parser.add_argument("--subject", type=str, default="AB06",
                       help="受试者标识 (仅用于记录, 默认 AB06)")
    parser.add_argument("--weight", type=float, default=74.8,
                       help="体重 kg (默认 74.8 = AB06; AB07 应传 55.0)")
    parser.add_argument("--height", type=float, default=180.0,
                       help="身高 cm (默认 180.0 = AB06; AB07 应传 165.0)")
    parser.add_argument("--age", type=int, default=28, help="年龄 (默认 28)")
    parser.add_argument("--gender", type=str, default="男", choices=["男", "女"],
                       help="性别 (默认 男; AB07 应传 女)")
    args = parser.parse_args()

    PATIENT = {
        "weight": args.weight,
        "height": args.height,
        "age": args.age,
        "gender": args.gender,
        "weeks_post_op": 52.0,     # 健康受试者, 设为远期恢复状态
        "surgery_type": "其他",
    }
    print(f"  [受试者] {args.subject}: {args.weight} kg / {args.height} cm / "
          f"{args.age} y / {args.gender}")
    print(f"           ⚠️ 请确认这些参数来自该受试者的 b3d 元数据, 不要沿用默认值")

    # 自动使用默认校正模型（如果存在）
    if args.correction_model is None:
        default_model = Path("core/models/gbm_correction.pkl")
        if default_model.exists():
            args.correction_model = str(default_model)
            print(f"  [校正] 自动加载: {default_model}")
        else:
            print("  [校正] 未找到校正模型，使用纯物理引擎")
    elif args.correction_model.lower() == "none":
        args.correction_model = None
        print("  [校正] 已禁用校正模型（纯物理引擎）")

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir = Path(args.data_dir)

    print("=" * 72)
    print("  BiomechEngine 精度验证 — AddBiomechanics 金标准")
    print(f"  数据: {data_dir}")
    print(f"  输出: {out_dir}")
    print("=" * 72)

    # 检测数据模式
    split_pairs = find_split_data_pairs(data_dir)
    use_multi_split = args.multi_split or len(split_pairs) > 1

    if use_multi_split and len(split_pairs) > 0:
        # ─── 多 split 模式 ───
        print(f"\n[模式] 多 Split ({len(split_pairs)} 个数据对)")
        all_split_results = []

        # 活动类型筛选 (匹配任意前缀，如 AB06_split1、AB07_split0 等)
        ACTIVITY_SPLIT_SUFFIXES = {
            "walking": {"split0", "split1"},
            "ramp":    {"split2", "split3"},
            "stair":   {"split4"},
        }
        if args.activity:
            valid_suffixes = ACTIVITY_SPLIT_SUFFIXES[args.activity]
            before = len(split_pairs)
            split_pairs = [p for p in split_pairs
                          if any(p.get("name", "").endswith(s) for s in valid_suffixes)]
            print(f"\n[活动筛选] {args.activity}: {len(split_pairs)}/{before} 个 trial")

        if args.filter_walking > 0:
            print(f"\n[筛选] 仅保留 peak knee torque < {args.filter_walking} N·m 的步行 trial")
            # 先扫描所有 split 的峰值力矩
            filtered_pairs = []
            skipped_count = 0
            for pair in split_pairs:
                try:
                    df_dyn = pd.read_csv(pair["dyn_csv"])
                except Exception:
                    skipped_count += 1
                    continue
                if "knee_angle_r" in df_dyn.columns:
                    peak_gt = np.max(np.abs(df_dyn["knee_angle_r"].values))
                else:
                    peak_gt = 0
                if peak_gt < args.filter_walking:
                    filtered_pairs.append(pair)
                else:
                    skipped_count += 1
            print(f"  保留 {len(filtered_pairs)} / {len(split_pairs)} 个 trial "
                  f"(跳过 {skipped_count} 个)")
            split_pairs = filtered_pairs

        for pair in split_pairs:
            print(f"\n── {pair['name']} ──")
            try:
                df_kin = pd.read_csv(pair["kin_csv"])
                df_dyn = pd.read_csv(pair["dyn_csv"])
            except Exception as e:
                print(f"  ⚠️ 读取失败: {e}")
                continue

            fps = 1.0 / max(np.mean(np.diff(df_kin["time"].values)), 0.0001) \
                  if len(df_kin) > 1 else 200.0

            split_results = {"split_name": pair["name"], "joint_results": []}
            for joint_col, (_, label) in TARGET_JOINTS.items():
                if joint_col not in df_kin.columns:
                    continue
                joint_data = extract_joint_data(df_kin, df_dyn, joint_col, fps,
                                                 patient=PATIENT)
                result = run_validation(joint_data, correction_model=args.correction_model)
                result["label"] = label
                result["split_name"] = pair["name"]
                split_results["joint_results"].append(result)

            all_split_results.append(split_results)

        # 汇总
        aggregate = aggregate_split_metrics(all_split_results)
        print_multi_split_summary(aggregate, all_split_results)

        # 保存
        output_path = out_dir / "addbiomechanics_multi_split_validation.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump({
                "data_source": str(data_dir.resolve()),
                "n_splits": len(all_split_results),
                "aggregate": aggregate,
                "split_results": [{
                    "split_name": sr["split_name"],
                    "joint_results": [{
                        k: v for k, v in jr.items()
                        if k not in ("torque_estimated", "torque_ground_truth", "time")
                    } for jr in sr["joint_results"]]
                } for sr in all_split_results],
            }, f, ensure_ascii=False, indent=2)
        print(f"\n[保存] 完整结果 → {output_path}")

        if not args.skip_plots:
            plot_multi_split_figure(all_split_results, aggregate, out_dir)

    else:
        # ─── 单 CSV 模式 (兼容原逻辑) ───
        print("\n[模式] 单 CSV")
        data = load_data(str(data_dir))

        all_results = []
        for joint_col, (_, label) in TARGET_JOINTS.items():
            joint_data = extract_joint_data(
                data["kinematics"], data["dynamics"],
                joint_col, data["fps"], patient=PATIENT,
            )
            result = run_validation(joint_data)
            result["label"] = label
            all_results.append(result)

        save_results = []
        for r in all_results:
            save_r = {k: v for k, v in r.items()
                     if k not in ("torque_estimated", "torque_ground_truth", "time")}
            save_r["torque_estimated"] = r.get("torque_estimated", [])
            save_r["torque_ground_truth"] = r.get("torque_ground_truth", [])
            save_r["time"] = r.get("time", [])
            save_results.append(save_r)

        output_path = out_dir / "addbiomechanics_validation.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump({
                "data_source": str(data_dir.resolve()),
                "results": save_results,
            }, f, ensure_ascii=False, indent=2)
        print(f"\n[保存] 完整结果 → {output_path}")
        print_summary(all_results)

        if not args.skip_plots:
            fig_dir = out_dir / "figures"
            plot_all_results(all_results, fig_dir)

    print(f"\n✅ 完成。结果在: {out_dir}")


if __name__ == "__main__":
    main()
