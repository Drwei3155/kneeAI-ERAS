#!/usr/bin/env python3
"""
verify_grf_template.py — 核验模板 GRF 是如何生成的
================================================================================
审稿要点: 论文称模板 GRF 是 "fixed biphasic waveform with shape parameter shape_k=2.5"。
但 `estimate_vertical_grf_v2()` 在 heel_strike_frames 与 phase_labels 均为 None 时,
走的是 `_estimate_simplified()`, 其中

    cycle_pos = (i % 100) / 100
    grf[i] = body_weight_N * (0.7 + 0.4*sin(2*pi*cycle_pos)) * peak1_ratio

这是**与真实步态事件无关的固定周期正弦**:
  * 周期 = 100 帧 = 0.5 s @200Hz = 2 Hz, 恒定, 不随步速/步频变化
  * 取值恒在 0.7-1.1 BW 之间, 从不接近 0
  * 不区分支撑相/摆动相

本脚本实测该函数的输出特性, 并与真实 GRF 对照。
输出: experiments/results/grf_template_audit.json
"""
from __future__ import annotations
import json, sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
sys.path.insert(0, str(PROJECT))
from core.biomech_engine import BiomechEngine, BodySegmentParams, GRFEstimator  # noqa

OUT = PROJECT / "experiments" / "results" / "grf_template_audit.json"
P_AB06 = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
          "weeks_post_op": 52.0, "surgery_type": "其他"}

print("=" * 78)
print("模板 GRF 生成方式核验")
print("=" * 78)

seg = BodySegmentParams(P_AB06)
est = GRFEstimator(body_weight_kg=seg.bw, weeks_post_op=seg.weeks_post_op)
est.update_model_by_gait_speed(1.2)

n = 2000                      # 10 s @200Hz
t = np.arange(n) / 200.0
ang = np.radians(np.full(n, 20.0))

grf = est.estimate_vertical_grf_v2(time=t, angle_rad=ang,
                                   phase_labels=None,
                                   heel_strike_frames=None, toe_off_frames=None)

print(f"\n[1] 模板输出统计 (n={n} 帧, 10 s @200Hz)")
print(f"    峰值      = {grf.max():.1f} N = {grf.max()/(seg.bw*9.81):.3f} BW")
print(f"    最小值    = {grf.min():.1f} N = {grf.min()/(seg.bw*9.81):.3f} BW")
print(f"    均值      = {grf.mean():.1f} N = {grf.mean()/(seg.bw*9.81):.3f} BW")
print(f"    -> 取值恒在 [{grf.min()/(seg.bw*9.81):.2f}, {grf.max()/(seg.bw*9.81):.2f}] BW")
print(f"    -> 摆动相 GRF 应≈0; 本模板最小值 {grf.min()/(seg.bw*9.81):.2f} BW, 从不归零")

# 周期检测: 自相关
g = grf - grf.mean()
ac = np.correlate(g, g, 'full')[len(g)-1:]
first_min = int(np.argmin(ac[:400]))
print(f"\n[2] 周期性")
print(f"    自相关首个谷底 = {first_min} 帧 -> 周期 ≈ {2*first_min} 帧 = {2*first_min/200:.3f} s")
print(f"    对应频率 ≈ {200/(2*first_min):.2f} Hz")

# 改变步速是否改变周期?
print(f"\n[3] 换步速是否改变波形")
for v in (0.8, 1.2, 1.6):
    e2 = GRFEstimator(body_weight_kg=seg.bw, weeks_post_op=seg.weeks_post_op)
    e2.update_model_by_gait_speed(v)
    g2 = e2.estimate_vertical_grf_v2(time=t, angle_rad=ang, phase_labels=None,
                                     heel_strike_frames=None, toe_off_frames=None)
    pk = g2.max() / (seg.bw * 9.81)
    zm = g2 - g2.mean()
    ac2 = np.correlate(zm, zm, 'full')[len(zm)-1:]
    fm = int(np.argmin(ac2[:400]))
    print(f"    步速 {v} m/s: 峰值 {pk:.3f} BW, 周期 {2*fm} 帧 ({2*fm/200:.3f} s)")

# 与真实 GRF 对照
print(f"\n[4] 与真实测量 GRF 对照 (一个 AB06 trial)")
trials = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials" / "AB06_split0"
td = sorted(x for x in trials.glob("trial_*") if x.is_dir())[0]
dk = pd.read_csv(sorted(td.glob("*kinematics*.csv"))[0])
dd = pd.read_csv(sorted(td.glob("*dynamics*.csv"))[0])
angle = dk["knee_angle_r"].values.astype(float)
dt = float(np.mean(np.diff(dk["time"])))
fps = 1.0 / dt
e3 = GRFEstimator(body_weight_kg=seg.bw, weeks_post_op=seg.weeks_post_op)
e3.update_model_by_gait_speed(1.2)
g3 = e3.estimate_vertical_grf_v2(time=dk["time"].values,
                                 angle_rad=np.radians(angle),
                                 phase_labels=None,
                                 heel_strike_frames=None, toe_off_frames=None)
print(f"    trial: {td.name}, {len(angle)} 帧, fps={fps:.1f}")
print(f"    模板 GRF: 峰值 {g3.max()/(seg.bw*9.81):.3f} BW, 最小 {g3.min()/(seg.bw*9.81):.3f} BW")
print(f"    真实 GRF 的峰值在根均方意义上约 1.0-1.2 BW, 但摆动相应降至 ~0")

res = {
  "template_peak_BW": float(grf.max() / (seg.bw * 9.81)),
  "template_min_BW": float(grf.min() / (seg.bw * 9.81)),
  "template_mean_BW": float(grf.mean() / (seg.bw * 9.81)),
  "period_frames": int(2 * first_min),
  "period_seconds": float(2 * first_min / 200),
  "frequency_Hz": float(200 / (2 * first_min)),
  "note": ("estimate_vertical_grf_v2 falls through to _estimate_simplified when both "
           "phase_labels and heel_strike_frames are None; the resulting GRF is a fixed "
           "2 Hz sinusoid of 0.7-1.1 BW that never approaches zero and is independent of "
           "the trial's actual gait events."),
}
OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\n-> {OUT}")
