#!/usr/bin/env python3
"""
decompose_moment_error.py — 分解膝力矩估计误差的来源
================================================================================
问题 (审稿要点)
----------------------------------------------------------------------------
论文报告未校正物理模型高估峰膝力矩 87% (142.3 vs 75.9 N·m)。87% 极大,
审稿人会怀疑是计算缺陷而非 "amplitude scaling"。

本脚本把 M_net = M_shank_i + M_shank_g + M_thigh_i + M_thigh_g + M_grf
的**各项分别量化**, 并测试关闭 GRF 项后的结果, 以判断:
   (a) GRF 项是否是主要误差源;
   (b) 关闭 GRF 后精度改善多少。

方法: 用 BiomechEngine 内部同构地重算各项 (直接读 bio 返回值中的中间量
不可得, 故复制其公式, 用同一 seg 参数与同一 ang_s/omega/alpha), 并检验
复算的 M_net 是否与原引擎输出一致。

输出: experiments/results/moment_error_decomposition.json
"""
from __future__ import annotations
import json, sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
sys.path.insert(0, str(PROJECT))
from core.biomech_engine import (BiomechEngine, BodySegmentParams, GRFEstimator,
                                 GRAVITY)  # noqa

OUT = PROJECT / "experiments" / "results" / "moment_error_decomposition.json"
P = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
     "weeks_post_op": 52.0, "surgery_type": "其他"}

print("=" * 80)
print("膝力矩误差来源分解")
print("=" * 80)

root = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
dirs = []
for sp in ("AB06_split0", "AB06_split1"):
    d = root / sp
    if d.is_dir():
        dirs += sorted(x for x in d.glob("trial_*") if x.is_dir())

seg = BodySegmentParams(P)

rows = []
for td in dirs[:40]:
    kin = sorted(td.glob("*kinematics*.csv")); dyn = sorted(td.glob("*dynamics*.csv"))
    if not kin or not dyn:
        continue
    dk = pd.read_csv(kin[0]); dd = pd.read_csv(dyn[0])
    if "knee_angle_r" not in dk.columns:
        continue
    angle = dk["knee_angle_r"].values.astype(float)
    gt = -dd["knee_angle_r"].values.astype(float)
    t = dk["time"].values
    if len(t) < 3:
        continue
    dt = float(np.mean(np.diff(t))); fps = 1.0 / max(dt, 1e-4)
    if np.nanmax(np.abs(gt)) > 150.0:
        continue
    rom = np.nanmax(angle) - np.nanmin(angle)
    if rom < 20 or rom > 85:
        continue
    hip = dk.get("hip_flexion_r", pd.Series(np.zeros(len(dk)))).values
    ankle = dk.get("ankle_angle_r", pd.Series(np.zeros(len(dk)))).values

    eng = BiomechEngine(seg, position="站立")
    bio = eng.process(angles_deg=angle.tolist(), fps=fps, frame_phases=None,
                      gait_speed_ms=1.2, hip_angles_deg=hip.tolist(),
                      ankle_angles_deg=ankle.tolist())
    m_net = np.array(bio["torque_net"])
    grf = np.array(bio.get("grf_vertical", []))
    ang_s = np.array(bio["angle_smooth"])
    omega = np.radians(np.array(bio["omega_deg"]))
    alpha = np.radians(np.array(bio["alpha_deg"]))

    m = min(len(m_net), len(gt), len(grf), len(ang_s))
    if m < 20:
        continue
    m_net, gt_, grf = m_net[:m], gt[:m], grf[:m]
    ang_s, omega, alpha = ang_s[:m], omega[:m], alpha[:m]
    keep = ~np.isnan(m_net) & ~np.isnan(gt_)
    if keep.sum() < 20:
        continue

    # ── 同构复算各项 (与 biomech_engine 相同公式) ──
    gfac = 1.0 if "站立" == "站立" else 0.15
    theta_shank = np.radians(ang_s)
    theta_thigh = np.radians(ang_s * 0.6)
    M_shank_i = seg.I_shank * alpha
    M_thigh_i = seg.I_thigh * alpha * 0.168
    M_shank_g = seg.m_shank * GRAVITY * seg.L_com_shank * np.cos(theta_shank) * gfac
    M_thigh_g = seg.m_thigh * GRAVITY * seg.L_com_thigh * np.cos(theta_thigh) * 0.30 * gfac
    ma = seg.L_shank * np.sin(np.radians(ang_s))
    a_norm = np.clip(ang_s / 15.0, 0.0, 1.0)
    v_dir = np.where(np.array(bio["omega_deg"])[:m] >= 0, 1.0, -1.0)
    M_grf = grf * ma * 0.5 * (a_norm + (1.0 - a_norm) * v_dir)
    M_grf = np.clip(M_grf, -seg.torq_max_ham * 0.5, seg.torq_max_quad * 1.2)

    recomputed = M_shank_i + M_shank_g + M_thigh_i + M_thigh_g + M_grf
    err_recon = float(np.nanmax(np.abs(recomputed[keep] - m_net[keep])))

    g = gt_[keep]
    rows.append({
        "trial": f"{td.parent.name}/{td.name}",
        "recon_maxdiff": err_recon,
        "gt_peak": float(np.nanmax(np.abs(g))),
        "full_peak": float(np.nanmax(np.abs(m_net[keep]))),
        "noGrf_peak": float(np.nanmax(np.abs(recomputed[keep] - M_grf[keep]))),
        "grf_term_rms": float(np.sqrt(np.nanmean(M_grf[keep] ** 2))),
        "grf_term_mean": float(np.nanmean(M_grf[keep])),
        "inertial_rms": float(np.sqrt(np.nanmean((M_shank_i + M_thigh_i)[keep] ** 2))),
        "grav_rms": float(np.sqrt(np.nanmean((M_shank_g + M_thigh_g)[keep] ** 2))),
        "gt_rms": float(np.sqrt(np.nanmean(g ** 2))),
    })

if not rows:
    print("  无可用 trial"); sys.exit(1)

R = {k: np.array([r[k] for r in rows]) for k in rows[0] if k != "trial"}
print(f"\n有效 trial: {len(rows)}")
print(f"  同构复算与引擎输出的最大偏差: {np.nanmax(R['recon_maxdiff']):.3e} N·m")
print(f"   -> {'复算与引擎一致, 分解可信' if np.nanmax(R['recon_maxdiff']) < 1e-6 else '复算不一致, 结果需谨慎'}")

print(f"\n[各项 RMS 幅值 (N·m), trial 间均值]")
print(f"  参考力矩 GT              {R['gt_rms'].mean():7.2f}")
print(f"  惯性项 (shank+thigh)     {R['inertial_rms'].mean():7.2f}")
print(f"  重力项 (shank+thigh)     {R['grav_rms'].mean():7.2f}")
print(f"  ** GRF 项 **             {R['grf_term_rms'].mean():7.2f}")
print(f"  GRF 项均值 (有符号)        {R['grf_term_mean'].mean():7.2f}")

print(f"\n[峰值对比 (N·m), trial 间均值]")
print(f"  参考峰值                 {R['gt_peak'].mean():7.1f}")
print(f"  完整模型                 {R['full_peak'].mean():7.1f}  "
      f"({100*(R['full_peak'].mean()/R['gt_peak'].mean()-1):+.1f}%)")
print(f"  去掉 GRF 项              {R['noGrf_peak'].mean():7.1f}  "
      f"({100*(R['noGrf_peak'].mean()/R['gt_peak'].mean()-1):+.1f}%)")

res = {
  "n_trials": len(rows),
  "recon_max_abs_diff": float(np.nanmax(R["recon_maxdiff"])),
  "rms": {
    "gt": float(R["gt_rms"].mean()),
    "inertial": float(R["inertial_rms"].mean()),
    "gravitational": float(R["grav_rms"].mean()),
    "grf_term": float(R["grf_term_rms"].mean()),
    "grf_term_signed_mean": float(R["grf_term_mean"].mean()),
  },
  "peaks": {
    "gt": float(R["gt_peak"].mean()),
    "full_model": float(R["full_peak"].mean()),
    "without_grf_term": float(R["noGrf_peak"].mean()),
    "full_overestimate_pct": float(100*(R["full_peak"].mean()/R["gt_peak"].mean()-1)),
    "noGrf_overestimate_pct": float(100*(R["noGrf_peak"].mean()/R["gt_peak"].mean()-1)),
  },
}
OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\n-> {OUT}")
