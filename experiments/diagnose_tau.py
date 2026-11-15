#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diagnose_tau.py — 清查 dynamics.csv 中"力矩"参考值的真实性质
================================================================================
背景: extract_all_ab06_trials.py 把 processingPasses[-1].tau 写成 dynamics.csv,
      列名沿用 kinematics 的 DOF 名 (含 "knee_angle_r"), 但内容是力矩 (N·m)。
      run_final_analysis.py 用 TORQUE_PEAK_THRESH = 150 N·m 过滤 trial。

本脚本核查:
  (1) dynamics.csv 的 knee_angle_r 列的峰值分布 (是否为合理膝力矩)
  (2) 150 N·m 过滤会剔除多少 trial
  (3) 被保留 trial 的峰值量级是否仍在生理范围
  (4) tau 是否被低通滤波
"""
import io, os, sys
import numpy as np

ROOT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
SPLITS = ["AB06_split0", "AB06_split1"]

print("=" * 96)
print("一、逐个 trial 的 dynamics.csv 'knee_angle_r' (实为膝力矩 tau, N·m) 峰值")
print("=" * 96)

rows = []
for sp in SPLITS:
    spdir = os.path.join(ROOT, sp)
    if not os.path.isdir(spdir):
        continue
    for td in sorted(os.listdir(spdir)):
        tdir = os.path.join(spdir, td)
        if not os.path.isdir(tdir):
            continue
        dyn = next((f for f in os.listdir(tdir) if f.endswith("_dynamics.csv")), None)
        kin = next((f for f in os.listdir(tdir) if f.endswith("_kinematics.csv")), None)
        if not dyn or not kin:
            continue
        with io.open(os.path.join(tdir, dyn), encoding="utf-8") as fh:
            hdr = fh.readline().strip().split(",")
            if "knee_angle_r" not in hdr:
                continue
            i = hdr.index("knee_angle_r")
            v = []
            for line in fh:
                p = line.strip().split(",")
                if len(p) > i:
                    try: v.append(float(p[i]))
                    except ValueError: pass
        v = np.array(v)
        if not len(v):
            continue
        # kinematics 的 ROM 用于判断是否步行
        with io.open(os.path.join(tdir, kin), encoding="utf-8") as fh:
            h2 = fh.readline().strip().split(",")
            j = h2.index("knee_angle_r") if "knee_angle_r" in h2 else None
            rom = np.nan
            if j is not None:
                a = []
                for line in fh:
                    p = line.strip().split(",")
                    if len(p) > j:
                        try: a.append(float(p[j]))
                        except ValueError: pass
                a = np.array(a)
                if len(a): rom = float(np.nanmax(a) - np.nanmin(a))
        rows.append(dict(split=sp, trial=td, n=len(v),
                         peak=float(np.max(np.abs(v))),
                         pmin=float(v.min()), pmax=float(v.max()),
                         sd=float(v.std(ddof=1)), rom=rom))

peaks = np.array([r["peak"] for r in rows])
print("  总 trial 数: %d" % len(rows))
print("  峰值 |tau| 分布: min=%.1f  P25=%.1f  中位=%.1f  P75=%.1f  max=%.1f N·m"
      % (peaks.min(), np.percentile(peaks, 25), np.median(peaks),
         np.percentile(peaks, 75), peaks.max()))
print("  平地步行膝力矩生理范围约 40-90 N·m (74.8 kg 成人)")

print()
print("=" * 96)
print("二、TORQUE_PEAK_THRESH = 150 N·m 的过滤效果")
print("=" * 96)
keep = [r for r in rows if r["peak"] <= 150]
drop = [r for r in rows if r["peak"] > 150]
print("  保留 %d 个, 剔除 %d 个" % (len(keep), len(drop)))
if drop:
    print("\n  被剔除的 trial (峰值 > 150 N·m, 按峰值排序, 前 20):")
    print("  %-14s %-10s %8s %9s %9s %9s" % ("split", "trial", "n", "peak", "min", "max"))
    for r in sorted(drop, key=lambda x: -x["peak"])[:20]:
        print("  %-14s %-10s %8d %9.1f %9.1f %9.1f"
              % (r["split"], r["trial"], r["n"], r["peak"], r["pmin"], r["pmax"]))
kp = np.array([r["peak"] for r in keep])
print("\n  保留 trial 的峰值: min=%.1f  中位=%.1f  max=%.1f N·m"
      % (kp.min(), np.median(kp), kp.max()))
print("  保留 trial ROM: min=%.1f  中位=%.1f  max=%.1f 度"
      % (np.nanmin([r["rom"] for r in keep]),
         np.nanmedian([r["rom"] for r in keep]),
         np.nanmax([r["rom"] for r in keep])))

print()
print("=" * 96)
print("三、连续性诊断 (tau 是否被滤波 / 是否为原始逆动力学)")
print("=" * 96)
# 取一个保留 trial 与一个剔除 trial, 看逐帧跳变
import itertools
for tag, pool in (("保留", keep), ("剔除", drop)):
    if not pool:
        continue
    r = pool[0]
    tdir = os.path.join(ROOT, r["split"], r["trial"])
    dyn = next(f for f in os.listdir(tdir) if f.endswith("_dynamics.csv"))
    with io.open(os.path.join(tdir, dyn), encoding="utf-8") as fh:
        hdr = fh.readline().strip().split(",")
        i = hdr.index("knee_angle_r")
        v = []
        for line in fh:
            p = line.strip().split(",")
            if len(p) > i:
                try: v.append(float(p[i]))
                except ValueError: pass
    v = np.array(v)
    if len(v) > 3:
        d = np.diff(v)
        print("  [%s] %s/%s  n=%d" % (tag, r["split"], r["trial"], len(v)))
        print("        相邻帧差 |Δ| 中位=%.3f  最大=%.2f  (原始ID常有尖峰; 滤波后应平滑)"
              % (np.median(np.abs(d)), np.max(np.abs(d))))
