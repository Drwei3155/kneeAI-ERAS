#!/usr/bin/env python3
"""
extract_all_ab06_trials.py — 从 AB06 全部 5 个 b3d split 批量提取 kinematics + dynamics
========================================================================================
此脚本需 nimblephysics 库支持。

用法:
  python experiments/extract_all_ab06_trials.py \
      --b3d_dir "e:/muscle/ke9.0/open source data" \
      --output_dir experiments/results/run_addbiomech/ab06_trials

输出:
  ab06_trials/
    split0/
      kinematics.csv        — 关节角度 (弧度)
      dynamics.csv           — 金标准逆动力学力矩 (N·m)
      subject_info.json      — 受试者信息 (体重/身高/年龄)
    split1/
      ...
    split2/
      ...
    ...
    all_splits_summary.csv   — 所有 split 的汇总指标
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

warnings.filterwarnings("ignore")


# ══════════════════════════════════════════════════════════════
#  1. 检测 nimblephysics
# ══════════════════════════════════════════════════════════════

def _find_nimblephysics():
    """尝试多种方式导入 nimblephysics。"""
    # 方式 1: 标准 import
    try:
        import nimblephysics
        return nimblephysics, "standard import"
    except ImportError:
        pass

    # 方式 2: 直接 import C++ 绑定
    try:
        import nimblephysics_libs._nimblephysics as nimble
        return nimble, "nimblephysics_libs"
    except ImportError:
        pass

    # 方式 3: 从源码目录导入
    src_path = Path(__file__).resolve().parent.parent.parent / "nimblephysics-master" / "python"
    if src_path.exists():
        sys.path.insert(0, str(src_path))
        try:
            import nimblephysics
            return nimblephysics, f"source: {src_path}"
        except ImportError:
            pass

    return None, ""


def _check_install_hint():
    """打印安装提示。"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║  nimblephysics 未安装。以下为安装方式：                      ║
║                                                              ║
║  方式 1 (推荐): pip 安装预编译 wheel                         ║
║    pip install nimblephysics                                 ║
║                                                              ║
║  方式 2: WSL 内安装 (Linux 兼容性更好)                       ║
║    wsl                                                       ║
║    pip install nimblephysics                                 ║
║                                                              ║
║  方式 3: 从源码编译                                          ║
║    cd nimblephysics-master                                   ║
║    pip install .                                             ║
║    (需要 CMake 3.10+, C++17 编译器, Eigen3)                  ║
║                                                              ║
║  安装后重新运行此脚本。                                      ║
╚══════════════════════════════════════════════════════════════╝
""")


# ══════════════════════════════════════════════════════════════
#  2. 从 b3d 提取数据的核心逻辑
# ══════════════════════════════════════════════════════════════

# AB06 的 AddBiomechanics 关节顺序 (23 DOF — "No_Arm" 版本无上肢)
# 参考 kinematics_input.csv 的列头
DOF_NAMES = [
    "pelvis_tilt", "pelvis_list", "pelvis_rotation",
    "pelvis_tx", "pelvis_ty", "pelvis_tz",
    "hip_flexion_r", "hip_adduction_r", "hip_rotation_r",
    "knee_angle_r", "ankle_angle_r", "subtalar_angle_r", "mtp_angle_r",
    "hip_flexion_l", "hip_adduction_l", "hip_rotation_l",
    "knee_angle_l", "ankle_angle_l", "subtalar_angle_l", "mtp_angle_l",
    "lumbar_extension", "lumbar_bending", "lumbar_rotation",
]


def extract_from_b3d(b3d_path: str, nimble_module) -> dict:
    """从单个 b3d 文件提取全部 trial 的 kinematics + dynamics。

    Args:
        b3d_path: b3d 文件路径
        nimble_module: 已导入的 nimblephysics 模块

    Returns:
        {
            "subject_mass_kg": float,
            "subject_height_m": float,
            "subject_age": int (或 -1 如果未记录),
            "num_trials": int,
            "num_dofs": int,
            "trials": [
                {
                    "trial_index": int,
                    "trial_length": int,
                    "time": [float, ...],
                    "kinematics_deg": {dof_name: [float, ...], ...},
                    "dynamics_Nm":   {dof_name: [float, ...], ...},
                    "grf_N":         np.ndarray 或 None,
                },
                ...
            ],
        }
    """
    subject = nimble_module.biomechanics.SubjectOnDisk(b3d_path)

    num_dofs   = subject.getNumDofs()
    num_trials = subject.getNumTrials()
    mass_kg    = subject.getMassKg()
    height_m   = subject.getHeightM() if hasattr(subject, 'getHeightM') else 1.75

    # 尝试读取年龄
    try:
        age = subject.getAge()
    except Exception:
        age = -1

    print(f"    受试者质量: {mass_kg:.1f} kg, 身高: {height_m:.2f} m, "
          f"DOF: {num_dofs}, Trials: {num_trials}")

    trials_data = []

    for trial_idx in range(num_trials):
        trial_len = subject.getTrialLength(trial_idx)
        if trial_len < 10:
            print(f"      Trial {trial_idx}: {trial_len} 帧 (跳过, 太短)")
            continue

        # 读取全部帧 (容错: 个别trial损坏时跳过, 继续提取后续trial)
        try:
            frames = subject.readFrames(trial_idx, 0, trial_len,
                                         stride=1,
                                         includeSensorData=False,
                                         includeProcessingPasses=True)
        except Exception as e:
            print(f"      Trial {trial_idx}: ⚠ b3d读取错误 (可能文件损坏): {e}")
            continue

        if len(frames) == 0:
            continue

        # 第一遍 processing pass = 原始运动学; 最后一遍 = 完整逆动力学
        n_frames = len(frames)
        first_passes = [frames[i].processingPasses[0] for i in range(n_frames)]
        last_passes  = [frames[i].processingPasses[-1] for i in range(n_frames)]

        # FPS 估算
        if n_frames >= 2:
            t0 = first_passes[0].timestamp if hasattr(first_passes[0], 'timestamp') else 0.0
            t1 = first_passes[-1].timestamp if hasattr(first_passes[-1], 'timestamp') else (n_frames / 200.0)
            dt = (t1 - t0) / max(n_frames - 1, 1)
            fps = 1.0 / max(dt, 0.0001)
        else:
            fps = 200.0

        # 提取运动学 (pos = joint angles in radians)
        time_series = np.arange(n_frames) / fps
        kinematics_deg = {}
        for j, name in enumerate(DOF_NAMES):
            if j < num_dofs:
                pos_rad = np.array([first_passes[i].pos[j] for i in range(n_frames)])
                kinematics_deg[name] = np.degrees(pos_rad).tolist()

        # 提取动力学 (tau = joint torques in N·m)
        dynamics_Nm = {}
        for j, name in enumerate(DOF_NAMES):
            if j < num_dofs:
                tau = np.array([last_passes[i].tau[j] for i in range(n_frames)])
                dynamics_Nm[name] = tau.tolist()

        # 提取 GRF (如有)
        grf_data = None
        try:
            grf_list = []
            for i in range(n_frames):
                grf = last_passes[i].groundContactWrenchesInRootFrame
                if grf is not None and len(grf) >= 6:
                    grf_list.append(list(grf[:6]))
            if grf_list:
                grf_data = np.array(grf_list)
        except Exception:
            pass

        trials_data.append({
            "trial_index": trial_idx,
            "trial_length": n_frames,
            "fps": round(fps, 1),
            "time": time_series.tolist(),
            "kinematics_deg": kinematics_deg,
            "dynamics_Nm": dynamics_Nm,
            "has_grf": grf_data is not None,
        })

        print(f"      Trial {trial_idx}: {n_frames} 帧, {fps:.0f} Hz, "
              f"GRF={'yes' if grf_data is not None else 'no'}")

    return {
        "subject_mass_kg": mass_kg,
        "subject_height_m": height_m,
        "subject_age": age,
        "num_dofs": num_dofs,
        "num_trials": num_trials,
        "trials": trials_data,
    }


# ══════════════════════════════════════════════════════════════
#  3. 保存为 CSV
# ══════════════════════════════════════════════════════════════

def save_trial_to_csv(trial: dict, out_dir: Path, split_name: str):
    """将单个 trial 保存为 kinematics.csv + dynamics.csv。"""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 构建 kinematics DataFrame
    kin_data = {"time": trial["time"]}
    for dof in DOF_NAMES:
        if dof in trial["kinematics_deg"]:
            kin_data[dof] = trial["kinematics_deg"][dof]
    df_kin = pd.DataFrame(kin_data)

    # 构建 dynamics DataFrame
    dyn_data = {"time": trial["time"]}
    for dof in DOF_NAMES:
        if dof in trial["dynamics_Nm"]:
            dyn_data[dof] = trial["dynamics_Nm"][dof]
    df_dyn = pd.DataFrame(dyn_data)

    kin_path = out_dir / f"{split_name}_kinematics.csv"
    dyn_path = out_dir / f"{split_name}_dynamics.csv"

    df_kin.to_csv(kin_path, index=False)
    df_dyn.to_csv(dyn_path, index=False)

    print(f"    保存: {kin_path.name} ({len(df_kin)} 帧)")
    print(f"    保存: {dyn_path.name} ({len(df_dyn)} 帧)")


# ══════════════════════════════════════════════════════════════
#  4. 主入口
# ══════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="从 b3d 文件批量提取 AddBiomechanics 运动学+动力学数据"
    )
    parser.add_argument("--b3d_dir", required=True,
                       help="包含 AB06_split*.b3d 的目录")
    parser.add_argument("--subject", default="AB06",
                     help="受试者前缀，例如 AB06 / AB09")
    parser.add_argument("--output_dir", default="experiments/results/run_addbiomech/ab06_trials",
                       help="输出目录")
    args = parser.parse_args()

    # 检测 nimblephysics
    nimble, source = _find_nimblephysics()
    if nimble is None:
        _check_install_hint()
        sys.exit(1)

    print(f"nimblephysics: {source}\n")

    b3d_dir = Path(args.b3d_dir)
    out_base = Path(args.output_dir)
    out_base.mkdir(parents=True, exist_ok=True)

    # 收集所有 AB06 split b3d
    b3d_files = sorted(b3d_dir.glob(f"{args.subject}_split*.b3d"))
    if not b3d_files:
        # 也许在子目录里
        b3d_files = sorted(b3d_dir.rglob(f"{args.subject}_split*.b3d"))

    print(f"找到 {len(b3d_files)} 个 AB06 b3d 文件:")
    for f in b3d_files:
        print(f"  {f.name}  ({f.stat().st_size / 1024 / 1024:.1f} MB)")
    print()

    # 汇总表
    all_summaries = []

    for b3d_path in b3d_files:
        split_name = b3d_path.stem  # e.g., "AB06_split0"
        print(f"[{split_name}]")

        try:
            data = extract_from_b3d(str(b3d_path), nimble)
        except Exception as e:
            print(f"  ❌ 提取失败: {e}")
            continue

        # 保存每个 trial
        for trial in data["trials"]:
            if len(data["trials"]) == 1:
                trial_dir = out_base / split_name
            else:
                trial_dir = out_base / split_name / f"trial_{trial['trial_index']}"

            save_trial_to_csv(trial, trial_dir, split_name)

            all_summaries.append({
                "split": split_name,
                "trial": trial["trial_index"],
                "n_frames": trial["trial_length"],
                "fps": trial["fps"],
                "has_grf": trial.get("has_grf", False),
                "mass_kg": data["subject_mass_kg"],
                "height_m": data["subject_height_m"],
                "age": data["subject_age"],
                "knee_rom_deg": round(
                    max(trial["kinematics_deg"].get("knee_angle_r", [0]))
                    - min(trial["kinematics_deg"].get("knee_angle_r", [0])), 1
                ) if "knee_angle_r" in trial["kinematics_deg"] else 0,
                "peak_knee_torque_Nm": round(
                    max(abs(np.array(trial["dynamics_Nm"].get("knee_angle_r", [0])))), 2
                ) if "knee_angle_r" in trial["dynamics_Nm"] else 0,
            })

        # 保存 subject_info
        info = {k: v for k, v in data.items() if k != "trials"}
        info_path = out_base / split_name / "subject_info.json"
        info_path.parent.mkdir(parents=True, exist_ok=True)
        with open(info_path, "w") as f:
            json.dump(info, f, indent=2, default=str)

    # 保存汇总 CSV
    if all_summaries:
        summary_path = out_base / "all_splits_summary.csv"
        pd.DataFrame(all_summaries).to_csv(summary_path, index=False)
        print(f"\n✅ 汇总保存: {summary_path}")
        print(f"   共 {len(all_summaries)} 个 trial, "
              f"{len(set(s['split'] for s in all_summaries))} 个 split")

    print("\n✅ 提取完成！")
    print(f"   数据位置: {out_base.resolve()}")
    print(f"   下一步:")
    print(f"     python experiments/validate_biomech_vs_addbiomechanics.py \\")
    print(f"       --data_dir {out_base.resolve()} \\")
    print(f"       --output_dir experiments/results/run_addbiomech")


if __name__ == "__main__":
    main()
