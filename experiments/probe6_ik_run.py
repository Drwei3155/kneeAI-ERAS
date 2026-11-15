#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe6_ik_run.py — 跑通单帧独立 IK, 与存储的 KINEMATICS pass 比较
================================================================================
路径: 观测标记点(28) + 模型 markersMap -> fitMarkersToWorldPositions -> 关节角
对比: b3d processingPasses[0].pos (即 AddBiomechanics 的 IK 结果)
"""
import os, re, sys, time
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

B3D = _p(r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d")
import nimblephysics as nimble

s = nimble.biomechanics.SubjectOnDisk(B3D)
osim = s.readOpenSimFile(0, "", True)
skel = osim.skeleton
dofnames = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]

# 读帧
fr = s.readFrames(0, 0, 5, stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
print("帧数 = %d, DOF 数 = %d" % (len(fr), skel.getNumDofs()))
print("DOF 名: %s" % dofnames)

# 构造 markers 列表: [(Body, localOffset, targetWorldPos)]
def build_markers(marker_obs):
    obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3]
           for p in marker_obs}
    out = []
    used = []
    for mname, val in osim.markersMap.items():
        body, off = val[0], np.asarray(val[1], dtype=float).ravel()[:3]
        if mname in obs:
            out.append((body, off, obs[mname]))
            used.append(mname)
    return out, used

markers, used = build_markers(fr[0].markerObservations)
print("构造 markers 数 = %d" % len(markers))
print("示例: body=%s off=%s target=%s"
      % (markers[0][0].getName(), np.round(markers[0][1], 4), np.round(markers[0][2], 4)))

print()
print("=" * 94)
print("单帧 IK 测试 (不同迭代数)")
print("=" * 94)
gt = np.array(fr[0].processingPasses[0].pos)   # 存储的 IK 结果 (rad)
print("  存储(AddBiomechanics IK) knee = %.5f rad (%.3f deg)"
      % (gt[dofnames.index("knee_angle_r")],
         np.degrees(gt[dofnames.index("knee_angle_r")])))

for iters in (10, 50, 200):
    skel.setPositions(np.zeros(skel.getNumDofs()))
    t0 = time.time()
    try:
        skel.fitMarkersToWorldPositions(markers, iters)
        dt = time.time() - t0
        p = skel.getPositions()
        err = np.abs(p - gt)
        print("  iters=%-4d 用时 %5.2fs  与存储IK最大差=%.5f rad (%.3f deg)  中位差=%.5f"
              % (iters, dt, err.max(), np.degrees(err.max()), np.median(err)))
        # 关键关节
        for jn in ("pelvis_tx", "hip_flexion_r", "knee_angle_r", "ankle_angle_r"):
            k = dofnames.index(jn)
            print("       %-16s mine=%9.5f  stored=%9.5f  diff=%8.5f" % (jn, p[k], gt[k], p[k] - gt[k]))
    except Exception as e:
        print("  iters=%-4d 失败: %s" % (iters, str(e)[:160]))
