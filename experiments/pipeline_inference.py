#!/usr/bin/env python3
"""
pipeline_inference.py — 全链路推理: 视频 → 膝角度 → 膝力矩 → 肌力
===============================================================
输入:  步行视频 (mp4/mov/avi)
输出:  膝力矩时间序列 + 肌力评估报告

管线:
  VisionEngine(YOLO) → 2D关键点 → 膝角度(deg) → BiomechEngine(+GBM) → 膝力矩(N·m) → 肌力

用法:
  python experiments/pipeline_inference.py --video <path> --output <dir>
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.biomech_engine import BiomechEngine, BodySegmentParams, estimate_muscle_strength
from core.vision_engine import VisionEngine


# ── 默认 YOLO 模型路径 ──
DEFAULT_MODEL = PROJECT_ROOT / "models/yolo11n-pose.pt"




def process_video(video_path: str, model_path: str, patient: dict,
                  output_dir: Path, fps_out: float = 30.0):
    """全链路处理一个视频文件。"""
    print(f"\n{'='*60}")
    print(f"  视频: {video_path}")
    print(f"  患者: {patient['weight']}kg, {patient['height']}cm, "
          f"{patient.get('weeks_post_op','?')}周术后")
    print(f"{'='*60}")

    # ── 初始化引擎 ──
    seg = BodySegmentParams(patient)
    engine = BiomechEngine(seg, position="站立",
                           correction_model=str(PROJECT_ROOT / "core/models/gbm_correction.pkl"))

    # ── 初始化 VisionEngine ──
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"❌ 无法打开视频: {video_path}")
        return None

    video_fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"  FPS: {video_fps:.1f}, 总帧数: {total_frames}")

    vision = VisionEngine(model_path)

    # ── 逐帧推理 ──
    knee_angles = []
    timestamps = []

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        result = vision.process_frame(frame)
        if result is not None and result["angle_valid"]:
            knee_angles.append(result["angle"])
        else:
            knee_angles.append(np.nan)
        timestamps.append(frame_idx / video_fps if video_fps > 0 else frame_idx / 30.0)
        frame_idx += 1

        if frame_idx % 100 == 0:
            print(f"  处理中... {frame_idx}/{total_frames}")

    cap.release()
    print(f"  共处理 {frame_idx} 帧")

    # ── 插值缺失和无效帧 ──
    angles_arr = np.array(knee_angles, dtype=np.float64)
    valid_mask = ~np.isnan(angles_arr)
    time_arr = np.array(timestamps)

    if valid_mask.sum() < 10:
        print("❌ 有效帧不足 (<10)")
        return None

    # 线性插值
    from scipy.interpolate import interp1d
    t_valid = time_arr[valid_mask]
    a_valid = angles_arr[valid_mask]

    # VisionEngine 返回的是 arccos 原始角度: 直膝≈180°, 屈曲≈90°
    # 转换为临床屈曲角: 直膝=0°, 屈曲=90°
    a_valid_flex = 180.0 - a_valid
    a_valid_flex = np.clip(a_valid_flex, 0, 100)

    interp = interp1d(t_valid, a_valid_flex, kind="linear",
                      bounds_error=False, fill_value=(a_valid_flex[0], a_valid_flex[-1]))
    angles_filled = interp(time_arr)
    angles_filled = np.clip(angles_filled, 0, 100)  # 膝角度合理范围

    # S-G 滤波平滑
    from scipy.signal import savgol_filter
    wl = min(21, len(angles_filled) // 10 * 2 + 1)
    if wl >= 5:
        angles_smooth = savgol_filter(angles_filled, wl, 3)
    else:
        angles_smooth = angles_filled

    # ── BiomechEngine 推理 ──
    real_fps = video_fps if video_fps > 0 else fps_out
    bio = engine.process(
        angles_deg=angles_smooth.tolist(),
        fps=real_fps,
        gait_speed_ms=1.2,
        hip_angles_deg=None,
        ankle_angles_deg=None,
    )

    torque_net = np.array(bio["torque_net"])
    muscle = estimate_muscle_strength(bio, seg)

    # ── 保存 ──
    output_dir.mkdir(parents=True, exist_ok=True)

    # 保存角度/力矩时序
    csv_path = output_dir / f"{Path(video_path).stem}_pipeline.csv"
    with open(csv_path, "w") as f:
        f.write("time_s,knee_angle_deg,knee_torque_Nm\n")
        for i in range(len(angles_smooth)):
            f.write(f"{time_arr[i]:.4f},{angles_smooth[i]:.2f},{torque_net[i]:.2f}\n")
    print(f"  [保存] 时序数据: {csv_path}")

    # 保存肌力报告
    report = {
        "video": video_path,
        "patient": patient,
        "fps": real_fps,
        "n_frames": len(angles_smooth),
        "knee_rom_deg": float(np.max(angles_smooth) - np.min(angles_smooth)),
        "knee_flex_max_deg": float(np.max(angles_smooth)),
        "peak_ext_torque_Nm": float(bio.get("peak_ext_torque", 0)),
        "peak_flex_torque_Nm": float(bio.get("peak_flex_torque", 0)),
        "total_work_Nm_deg": float(bio.get("total_work", 0)),
        "peak_power_W": float(bio.get("peak_power", 0)),
        "muscle_strength": muscle,
        "correction_model_used": str(PROJECT_ROOT / "core/models/gbm_correction.pkl"),
    }
    report_path = output_dir / f"{Path(video_path).stem}_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"  [保存] 肌力报告: {report_path}")

    # 打印摘要
    print(f"\n  ── 肌力评估摘要 ──")
    print(f"  膝 ROM:        {report['knee_rom_deg']:.1f}°")
    print(f"  伸肌峰值力矩:   {report['peak_ext_torque_Nm']:.1f} N·m")
    print(f"  屈肌峰值力矩:   {report['peak_flex_torque_Nm']:.1f} N·m")
    print(f"  股四头肌力:     {muscle['quad']:.0f} N")
    print(f"  腘绳肌力:       {muscle['ham']:.0f} N")
    print(f"  综合评分:       {muscle['composite']:.1f}")

    return report


def main():
    parser = argparse.ArgumentParser(description="全链路推理")
    parser.add_argument("--video", required=True, help="输入视频路径")
    parser.add_argument("--output", default="experiments/results/pipeline_output",
                       help="输出目录")
    parser.add_argument("--model", default=str(DEFAULT_MODEL),
                       help="YOLO 模型路径")
    parser.add_argument("--weight", type=float, default=75.0, help="体重 kg")
    parser.add_argument("--height", type=float, default=175.0, help="身高 cm")
    parser.add_argument("--weeks_post_op", type=float, default=52.0,
                       help="术后周数 (默认52=健康)")
    parser.add_argument("--side", choices=["right", "left"], default="right",
                       help="分析侧")
    args = parser.parse_args()

    patient = {
        "weight": args.weight,
        "height": args.height,
        "age": 30,
        "gender": "男",
        "weeks_post_op": args.weeks_post_op,
        "surgery_type": "其他",
    }

    output_dir = Path(args.output)
    process_video(args.video, args.model, patient, output_dir)


if __name__ == "__main__":
    main()
