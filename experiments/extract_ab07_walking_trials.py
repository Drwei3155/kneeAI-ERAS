#!/usr/bin/env python3
"""
extract_ab07_walking_trials.py — 从 AB07 b3d 文件中提取平地步行 trial 为 CSV
================================================================================
读取 AB07 split0 (levelground_cw), split1 (levelground_ccw), split5 (treadmill)
中的步行 trial，提取关节运动学 (kinematics) 和动力学 (dynamics) 数据，
保存为与 AB06 一致的 CSV 格式，供 train_correction_model.py 使用。

输出目录: experiments/results/run_addbiomech/ab07_trials/

用法:
  python3 experiments/extract_ab07_walking_trials.py \
      --b3d_dir "/mnt/e/muscle/ke9.0/open source data/AB07" \
      --output_dir experiments/results/run_addbiomech/ab07_trials
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

nimble = None
try:
    import nimblephysics
    nimble = nimblephysics
except ImportError:
    try:
        import nimblephysics_libs._nimblephysics as nimble
    except ImportError:
        pass

if nimble is None:
    print("❌ nimblephysics 未安装。请先: pip install nimblephysics")
    sys.exit(1)

DOF_NAMES = [
    "pelvis_tilt", "pelvis_list", "pelvis_rotation",
    "pelvis_tx", "pelvis_ty", "pelvis_tz",
    "hip_flexion_r", "hip_adduction_r", "hip_rotation_r",
    "knee_angle_r", "ankle_angle_r", "subtalar_angle_r", "mtp_angle_r",
    "hip_flexion_l", "hip_adduction_l", "hip_rotation_l",
    "knee_angle_l", "ankle_angle_l", "subtalar_angle_l", "mtp_angle_l",
    "lumbar_extension", "lumbar_bending", "lumbar_rotation",
]

# 要处理的 split（只取平地步行）
WALKING_SPLITS = ["AB07_split0", "AB07_split1", "AB07_split5"]


def extract_walking_trials(b3d_path: Path, split_name: str, output_dir: Path) -> int:
    """从单个 b3d 文件中提取所有平地步行 trial，保存为 CSV。"""
    subject = nimble.biomechanics.SubjectOnDisk(str(b3d_path))
    num_dofs = subject.getNumDofs()
    num_trials = subject.getNumTrials()
    mass_kg = subject.getMassKg()
    height_m = subject.getHeightM() if hasattr(subject, 'getHeightM') else 1.75

    print(f"\n{'='*60}")
    print(f"  {split_name}: {num_trials} trials, {mass_kg:.0f}kg, {height_m:.2f}m")
    print(f"{'='*60}")

    knee_idx = DOF_NAMES.index("knee_angle_r") if "knee_angle_r" in DOF_NAMES else 9
    hip_idx = DOF_NAMES.index("hip_flexion_r") if "hip_flexion_r" in DOF_NAMES else 7
    ankle_idx = DOF_NAMES.index("ankle_angle_r") if "ankle_angle_r" in DOF_NAMES else 10

    exported = 0

    for trial_idx in range(num_trials):
        trial_len = subject.getTrialLength(trial_idx)
        if trial_len < 10:
            continue

        trial_name = ""
        try:
            trial_name = subject.getTrialName(trial_idx)
        except Exception:
            pass

        # 只导出平地步行 trial: levelground_* 或 treadmill_*
        is_walking = trial_name.startswith("levelground_") or trial_name.startswith("treadmill_")
        if not is_walking:
            continue

        # 读取帧数据
        frames = subject.readFrames(trial_idx, 0, trial_len,
                                     stride=1,
                                     includeSensorData=False,
                                     includeProcessingPasses=True)
        nf = len(frames)
        if nf < 20:
            continue

        # 膝盖角度范围二次验证：排除 ROM 过小/过大的异常 trial
        first_passes = [frames[i].processingPasses[0] for i in range(nf)]
        knee_angles = np.array([first_passes[i].pos[knee_idx] for i in range(nf)])
        knee_deg = np.degrees(knee_angles)
        rom = float(np.max(knee_deg) - np.min(knee_deg))
        if rom < 20 or rom > 85:
            continue

        # 提取运动学
        kin_data = {"time": np.arange(nf) * 0.005}  # 200 Hz
        for d, name in enumerate(DOF_NAMES):
            if d < num_dofs:
                kin_data[name] = np.degrees([first_passes[i].pos[d] for i in range(nf)])
            else:
                kin_data[name] = np.zeros(nf)

        # 提取动力学 (last processing pass = ID results)
        last_passes = [frames[i].processingPasses[-1] for i in range(nf)]
        dyn_data = {"time": np.arange(nf) * 0.005}
        for d, name in enumerate(DOF_NAMES):
            if d < num_dofs:
                dyn_data[name] = [last_passes[i].tau[d] for i in range(nf)]
            else:
                dyn_data[name] = np.zeros(nf)

        # 保存
        trial_dir = output_dir / f"{split_name}" / f"trial_{exported}"
        trial_dir.mkdir(parents=True, exist_ok=True)

        df_kin = pd.DataFrame(kin_data)
        df_dyn = pd.DataFrame(dyn_data)
        df_kin.to_csv(trial_dir / f"{split_name}_kinematics.csv", index=False)
        df_dyn.to_csv(trial_dir / f"{split_name}_dynamics.csv", index=False)

        print(f"  T{trial_idx:2d} → trial_{exported:3d} | {nf:5d}f  ROM={rom:5.1f}°  {trial_name}")
        exported += 1

    return exported


def main():
    parser = argparse.ArgumentParser(description="从 AB07 b3d 提取平地步行 trial")
    parser.add_argument("--b3d_dir", required=True, help="AB07 b3d 目录")
    parser.add_argument("--output_dir",
                        default="experiments/results/run_addbiomech/ab07_trials")
    args = parser.parse_args()

    b3d_dir = Path(args.b3d_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    b3d_files = sorted(b3d_dir.glob("AB07_split*.b3d"))
    total_exported = 0

    for b3d_path in b3d_files:
        split_name = b3d_path.stem
        if split_name not in WALKING_SPLITS:
            print(f"  跳过 {b3d_path.name} (非平地步行 split)")
            continue
        n = extract_walking_trials(b3d_path, split_name, out_dir)
        total_exported += n

    # 汇总
    print(f"\n{'='*60}")
    print(f"  共导出 {total_exported} 个平地步行 trial")
    print(f"  输出目录: {out_dir.resolve()}")
    print(f"{'='*60}")

    with open(out_dir / "extraction_summary.json", "w") as f:
        json.dump({
            "total_trials": total_exported,
            "splits": WALKING_SPLITS,
            "output_dir": str(out_dir.resolve()),
        }, f, indent=2)


if __name__ == "__main__":
    main()
