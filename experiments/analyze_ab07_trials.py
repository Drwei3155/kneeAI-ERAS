#!/usr/bin/env python3
"""
analyze_ab07_trials.py — 分析 AB07 b3d 文件中的 trial 工况
=========================================================
逐个读取 AB07 split 的 b3d 文件，提取每个 trial 的：
  - trial 名称/描述（从 nimblephysics metadata）
  - 帧数、FPS
  - 膝角度范围（ROM）
  - 膝力矩范围（峰峰值）
  - GRF 有无

基于以上信息将每个 trial 分类为：
  - 步行 (walking)
  - 未知/需要人工确认 (unknown)

用法:
  python experiments/analyze_ab07_trials.py \
      --b3d_dir "e:/muscle/ke9.0/open source data/AB07" \
      --output_dir experiments/results/analysis/ab07_analysis
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

# ── 导入 nimblephysics ──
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


def classify_trial(trial_name: str, trial_idx: int, n_frames: int,
                   knee_rom: float, peak_torque: float,
                   knee_flex_mean: float) -> str:
    """根据 trial 元信息和运动学特征分类。

    分类规则（参考 Perry & Burnfield 2010）:
      - 步行 (walking):
        (1) 膝 ROM 30-75°（正常步态范围）
        (2) 膝力矩峰峰值 < 150 N·m（正常步行一般 < 100 N·m）
        (3) 平均膝屈角 < 40°（步行中膝不完全深屈）
      - 超出以上范围 → unknown（可能是深蹲/跳跃/数据异常）
    """
    reasons = []

    # 规则1: 峰膝力矩 — 步行一般 < 100 N·m
    if peak_torque < 100:
        reasons.append("torque<100")
    elif peak_torque < 150:
        reasons.append(f"torque={peak_torque:.0f} (边缘)")
    else:
        return f"non-walking (高力矩: {peak_torque:.0f} N·m)"

    # 规则2: 膝ROM
    if 25 <= knee_rom <= 80:
        reasons.append(f"ROM={knee_rom:.0f}°")
    elif knee_rom < 25:
        return f"non-walking (ROM过小: {knee_rom:.0f}° — 可能只有局部微动)"
    else:
        return f"non-walking (ROM过大: {knee_rom:.0f}° — 可能深蹲)"

    # 规则3: 平均屈膝角 — 步行中不会持续深屈
    if knee_flex_mean < 35:
        reasons.append(f"flex_mean={knee_flex_mean:.0f}°")
    else:
        return f"non-walking (屈角持续过大: {knee_flex_mean:.0f}°)"

    return "walking"


def analyze_b3d(b3d_path: Path, split_name: str) -> list[dict]:
    """分析单个 b3d 文件的所有 trial。"""
    subject = nimble.biomechanics.SubjectOnDisk(str(b3d_path))

    num_trials = subject.getNumTrials()
    mass_kg = subject.getMassKg()
    height_m = subject.getHeightM() if hasattr(subject, 'getHeightM') else 1.75
    num_dofs = subject.getNumDofs()

    print(f"\n{'='*65}")
    print(f"  {b3d_path.name} ({b3d_path.stat().st_size/1024/1024:.0f} MB)")
    print(f"  质量={mass_kg:.0f}kg, 身高={height_m:.2f}m")
    print(f"  DOF={num_dofs}, 试次总数={num_trials}")
    print(f"{'='*65}")

    results = []
    walking_count = 0

    for trial_idx in range(num_trials):
        trial_len = subject.getTrialLength(trial_idx)
        if trial_len < 10:
            continue

        # 读取 trial 名称
        trial_name = ""
        try:
            trial_name = subject.getTrialName(trial_idx)
        except Exception:
            pass

        # 读取帧数据
        frames = subject.readFrames(trial_idx, 0, trial_len,
                                     stride=1,
                                     includeSensorData=False,
                                     includeProcessingPasses=True)
        if len(frames) == 0:
            continue

        first_passes = [frames[i].processingPasses[0] for i in range(len(frames))]

        # 膝角度/力矩
        knee_idx = DOF_NAMES.index("knee_angle_r") if "knee_angle_r" in DOF_NAMES else -1
        hip_idx = DOF_NAMES.index("hip_flexion_r") if "hip_flexion_r" in DOF_NAMES else -1

        if knee_idx < 0 or knee_idx >= num_dofs:
            continue

        knee_angles = np.array([first_passes[i].pos[knee_idx] for i in range(len(frames))])
        knee_angles_deg = np.degrees(knee_angles)

        # 动力学 (从 last processing pass)
        last_passes = [frames[i].processingPasses[-1] for i in range(len(frames))]
        knee_torque = np.array([last_passes[i].tau[knee_idx] for i in range(len(frames))])

        # 髋角度
        hip_angles_deg = None
        if hip_idx >= 0 and hip_idx < num_dofs:
            hip_angles = np.array([first_passes[i].pos[hip_idx] for i in range(len(frames))])
            hip_angles_deg = np.degrees(hip_angles)

        # FPS
        nf = len(frames)
        fps = 200.0
        if nf >= 2:
            t0 = first_passes[0].timestamp if hasattr(first_passes[0], 'timestamp') else 0.0
            t1 = first_passes[-1].timestamp if hasattr(first_passes[-1], 'timestamp') else nf / 200.0
            dt = (t1 - t0) / max(nf - 1, 1)
            if dt > 0:
                fps = 1.0 / dt

        rom = float(np.max(knee_angles_deg) - np.min(knee_angles_deg))
        peak_torque_abs = float(np.max(np.abs(knee_torque)))
        knee_flex_mean = float(np.mean(knee_angles_deg))

        classification = classify_trial(
            trial_name, trial_idx, nf,
            rom, peak_torque_abs, knee_flex_mean,
        )

        if classification == "walking":
            walking_count += 1

        info = {
            "split": split_name,
            "trial_idx": trial_idx,
            "trial_name": trial_name or "-",
            "n_frames": nf,
            "fps": round(fps, 1),
            "knee_rom_deg": round(rom, 1),
            "knee_angle_range": [
                round(float(np.min(knee_angles_deg)), 1),
                round(float(np.max(knee_angles_deg)), 1),
            ],
            "knee_torque_range_Nm": [
                round(float(np.min(knee_torque)), 1),
                round(float(np.max(knee_torque)), 1),
            ],
            "knee_peak_torque_Nm": round(peak_torque_abs, 1),
            "knee_flex_mean_deg": round(knee_flex_mean, 1),
            "hip_flex_mean_deg": round(float(np.mean(hip_angles_deg)), 1) if hip_angles_deg is not None else None,
            "duration_s": round(nf / fps, 2),
            "classification": classification,
        }
        results.append(info)

        tag = "✅" if classification == "walking" else "⚠️"
        print(f"  T{trial_idx:2d} [{tag}] {classification:30s}  "
              f"{nf:5d}f {rom:5.1f}°  torque={peak_torque_abs:6.1f}Nm  "
              f"knee_flex={knee_flex_mean:5.1f}°  "
              f"{trial_name or ''}")

    print(f"\n  → 共 {len(results)} trials, 其中步行 {walking_count} 个")
    return results


def main():
    parser = argparse.ArgumentParser(description="AB07 工况分析")
    parser.add_argument("--b3d_dir", required=True, help="AB07 b3d 目录")
    parser.add_argument("--output_dir", default="experiments/results/analysis/ab07_analysis")
    args = parser.parse_args()

    b3d_dir = Path(args.b3d_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    b3d_files = sorted(b3d_dir.glob("AB07_split*.b3d"))
    if not b3d_files:
        b3d_files = sorted(b3d_dir.rglob("AB07_split*.b3d"))

    print(f"找到 {len(b3d_files)} 个 AB07 b3d 文件")
    for f in b3d_files:
        print(f"  {f.name}  ({f.stat().st_size/1024/1024:.0f} MB)")

    all_trials = []
    for b3d_path in b3d_files:
        split_name = b3d_path.stem
        trials = analyze_b3d(b3d_path, split_name)
        all_trials.extend(trials)

    # 汇总
    df_summary = []
    for t in all_trials:
        df_summary.append(t)

    # 保存
    report = {
        "total_trials": len(all_trials),
        "walking_trials": sum(1 for t in all_trials if t["classification"] == "walking"),
        "walking_splits": list(set(t["split"] for t in all_trials if t["classification"] == "walking")),
        "per_split": {},
    }

    for t in all_trials:
        s = t["split"]
        if s not in report["per_split"]:
            report["per_split"][s] = {"total": 0, "walking": 0}
        report["per_split"][s]["total"] += 1
        if t["classification"] == "walking":
            report["per_split"][s]["walking"] += 1

    with open(out_dir / "ab07_classification.json", "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    # 保存详细列表
    with open(out_dir / "ab07_trial_list.json", "w") as f:
        json.dump(all_trials, f, indent=2, ensure_ascii=False)

    # 打印汇总
    print(f"\n{'='*65}")
    print(f"  AB07 工况分类汇总")
    print(f"{'='*65}")
    print(f"  总 trial 数:       {report['total_trials']}")
    print(f"  步行 trial 数:     {report['walking_trials']}")
    print(f"  含步行的 split:    {report['walking_splits']}")
    print(f"\n  各 split 统计:")
    for split_name, counts in sorted(report["per_split"].items()):
        print(f"    {split_name}: {counts['walking']}/{counts['total']} walking")
    print(f"\n  分类详情已保存: {out_dir}/ab07_classification.json")
    print(f"  Trial列表已保存: {out_dir}/ab07_trial_list.json")


if __name__ == "__main__":
    main()
