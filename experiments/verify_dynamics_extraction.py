#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_dynamics_extraction.py — 用 nimblephysics 直读 b3d, 核对 dynamics.csv 是否忠实
================================================================================
目的: 排除"提取脚本搬错索引/搬错 pass/加错符号"的可能。
做法: 对若干 trial, 用 nimblephysics 直接读 processingPasses[-1].tau[knee_dof],
      与 CSV 中 knee_angle_r 列逐帧比较 (应完全一致)。
"""
import io, os, re, sys
import numpy as np

ROOT_WIN = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
B3D_WIN = r"E:\muscle\ke9.0\open source data\AB06"
OUT_WIN = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\dynamics_extraction_check.json"


def _p(p):
    """Windows 路径 -> 当前平台可用路径 (在 WSL 下改成 /mnt/<drive>/...)"""
    if os.name == "nt":
        return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p


ROOT = _p(ROOT_WIN)
B3D = _p(B3D_WIN)
OUT = _p(OUT_WIN)

import nimblephysics as nimble

DOF_NAMES = ["pelvis_tilt", "pelvis_list", "pelvis_rotation", "pelvis_tx", "pelvis_ty",
             "pelvis_tz", "hip_flexion_r", "hip_adduction_r", "hip_rotation_r",
             "knee_angle_r", "ankle_angle_r", "subtalar_angle_r", "mtp_angle_r",
             "hip_flexion_l", "hip_adduction_l", "hip_rotation_l", "knee_angle_l",
             "ankle_angle_l", "subtalar_angle_l", "mtp_angle_l", "lumbar_extension",
             "lumbar_bending", "lumbar_rotation"]

KNEE_IDX = DOF_NAMES.index("knee_angle_r")
CHECKS = [("AB06_split0", "trial_0", 0),
          ("AB06_split0", "trial_5", 5),
          ("AB06_split1", "trial_0", 0),
          ("AB06_split1", "trial_10", 10)]

print("=" * 96)
print("b3d 直读 tau vs dynamics.csv 逐帧核对")
print("=" * 96)

results = []
for split, tname, tidx in CHECKS:
    tdir = os.path.join(ROOT, split, tname)
    dyn = next((f for f in os.listdir(tdir) if f.endswith("_dynamics.csv")), None)
    if not dyn:
        print("  跳过 %s/%s (无 dynamics.csv)" % (split, tname)); continue

    # CSV 中的值
    with io.open(os.path.join(tdir, dyn), encoding="utf-8") as fh:
        hdr = fh.readline().strip().split(",")
        i = hdr.index("knee_angle_r")
        csv_v = []
        for line in fh:
            p = line.strip().split(",")
            if len(p) > i:
                try: csv_v.append(float(p[i]))
                except ValueError: pass
    csv_v = np.array(csv_v)

    # b3d 直读
    subj = nimble.biomechanics.SubjectOnDisk(os.path.join(B3D, split + ".b3d"))
    n = subj.getTrialLength(tidx)
    frames = subj.readFrames(tidx, 0, n, stride=1,
                             includeSensorData=False, includeProcessingPasses=True)
    b3d_v = np.array([fr.processingPasses[-1].tau[KNEE_IDX] for fr in frames])
    npass = len(frames[0].processingPasses)

    m = min(len(csv_v), len(b3d_v))
    a, b = csv_v[:m], b3d_v[:m]
    same = np.allclose(a, b, rtol=0, atol=1e-9)
    maxd = float(np.max(np.abs(a - b))) if m else float("nan")
    rel = float(maxd / max(1e-9, np.max(np.abs(b))))

    print("\n  %s/%s  (b3d trial %d, %d 帧, %d passes)" % (split, tname, tidx, n, npass))
    print("    CSV  n=%d  峰值=%.3f" % (len(csv_v), np.max(np.abs(csv_v))))
    print("    b3d  n=%d  峰值=%.3f" % (len(b3d_v), np.max(np.abs(b3d_v))))
    print("    逐帧完全一致: %s   最大差=%.3e (相对 %.2e)" % (same, maxd, rel))
    if not same:
        d = np.abs(a - b)
        k = int(np.argmax(d))
        print("    首个最大差异在帧 %d: CSV=%.6f  b3d=%.6f" % (k, a[k], b[k]))
    results.append(dict(split=split, trial=tname, n_csv=len(csv_v), n_b3d=len(b3d_v),
                        identical=bool(same), max_abs_diff=maxd,
                        csv_peak=float(np.max(np.abs(csv_v))),
                        b3d_peak=float(np.max(np.abs(b3d_v)))))

print()
print("=" * 96)
ok = all(r["identical"] for r in results)
print("结论: dynamics.csv 与 b3d 中的 tau %s" % ("完全一致 (提取忠实)" if ok else "不一致 —— 提取有误"))
print("=" * 96)

import json
json.dump({"checks": results, "all_identical": ok},
          io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("-> %s" % OUT)
