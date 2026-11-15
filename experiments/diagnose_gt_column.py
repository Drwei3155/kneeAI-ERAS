#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diagnose_gt_column.py — 判定 run_final_analysis.py 用的"力矩参考"到底是什么量
================================================================================
疑点: run_final_analysis.py L147 读的是 df_d["knee_angle_r"] —— 而 kinematics.csv
      里的 knee_angle_r 是**角度(度)**, dynamics.csv 里的 knee_angle_r 才是**力矩(N·m)**。
本脚本对比同一 trial 两个文件的 knee_angle_r 列, 判定哪一个是力矩。
"""
import io, os, sys
import numpy as np

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
CAND = [os.path.join(D, "AB06_split0", "trial_0"),
        os.path.join(D, "AB06_split1", "trial_0")]

for td in CAND:
    if not os.path.isdir(td):
        continue
    kin = next((f for f in os.listdir(td) if f.endswith("_kinematics.csv")), None)
    dyn = next((f for f in os.listdir(td) if f.endswith("_dynamics.csv")), None)
    print("=" * 94)
    print(td)
    print("=" * 94)

    def col(path, name):
        with io.open(path, encoding="utf-8") as fh:
            hdr = fh.readline().strip().split(",")
            if name not in hdr:
                return None
            idx = hdr.index(name)
            vals = []
            for line in fh:
                parts = line.strip().split(",")
                if len(parts) > idx:
                    try:
                        vals.append(float(parts[idx]))
                    except ValueError:
                        pass
        return np.array(vals)

    for label, path in (("kinematics.csv", os.path.join(td, kin) if kin else None),
                        ("dynamics.csv", os.path.join(td, dyn) if dyn else None)):
        if path is None:
            print("  %-16s (文件缺失)" % label); continue
        with io.open(path, encoding="utf-8") as fh:
            hdr = fh.readline().strip().split(",")
        v = col(path, "knee_angle_r")
        print("  %-16s 列数 %-3d  含 knee_angle_r: %s" % (label, len(hdr), v is not None))
        if v is not None and len(v):
            print("       n=%d  min=%8.3f  max=%8.3f  mean=%8.3f  SD=%7.3f"
                  % (len(v), v.min(), v.max(), v.mean(), v.std(ddof=1)))
            print("       |峰值| = %.3f" % np.max(np.abs(v)))

    # 直接判定
    print("\n  --- 判定 ---")
    vk = col(os.path.join(td, kin), "knee_angle_r") if kin else None
    vd = col(os.path.join(td, dyn), "knee_angle_r") if dyn else None
    if vk is not None and vd is not None:
        n = min(len(vk), len(vd))
        r = np.corrcoef(vk[:n], vd[:n])[0, 1]
        print("      角度列 |峰值| = %.3f (度, 平地步行膝角约 60-70°) " % np.max(np.abs(vk)))
        print("      力矩列 |峰值| = %.3f (N·m, 平地步行膝力矩约 40-90 N·m)" % np.max(np.abs(vd)))
        print("      两列相关系数 r = %.4f" % r)
        if np.max(np.abs(vk)) > 150:
            print("      !! 角度列峰值 > 150 -> 该列不是平地步行正常角度")
        print("      -> run_final_analysis.py 用的是 **角度列(度)**, 不是力矩列(N·m)"
              if abs(np.max(np.abs(vk)) - 70) < 40 else "      -> 需人工判断")
    print()
