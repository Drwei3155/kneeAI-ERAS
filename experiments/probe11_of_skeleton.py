#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe11_of_skeleton.py — 决定性测试: 用 of.skeleton 自己的 body 对象构造 markers
================================================================================
假设: markersMap 的 body 指针悬空; 但 OpenSimFile 内部的 skeleton 有自己的 body 对象。
      用 skel.getBodyNode(i) 按名字匹配, 重建 (body, offset, target) 三元组。
"""
import os, re, sys, faulthandler, time
faulthandler.enable()
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

B3D = _p(r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d")
import nimblephysics as nimble
def step(m): print("%s" % m, flush=True)

s = nimble.biomechanics.SubjectOnDisk(B3D)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
dn = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]

# 骨架内 body 名 -> 对象
bl = {}
for i in range(skel.getNumBodyNodes()):
    b = skel.getBodyNode(i)
    bl[b.getName()] = b
step("skel bodies: %s" % sorted(bl.keys()))

fr = s.readFrames(0, 0, 2, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3]
       for p in fr[0].markerObservations}
gt = np.array(fr[0].processingPasses[0].pos)
step("obs=%d  gt(knee)=%.5f" % (len(obs), gt[dn.index("knee_angle_r")]))

# 用骨架自己的 body 重建
mk = []
for mn, val in of.markersMap.items():
    bname = val[0].getName()
    if mn not in obs:
        continue
    if bname not in bl:
        step("  !! 骨架中无 body %s (标记点 %s)" % (bname, mn)); continue
    mk.append((bl[bname], np.asarray(val[1], dtype=float).ravel()[:3], obs[mn]))
step("重建 markers = %d" % len(mk))

step("")
step("T1: getMarkerWorldPositions(重建的 mk)")
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    wp = skel.getMarkerWorldPositions(mk)
    arr = np.asarray(wp, dtype=float)
    step("   ok  shape=%s  首3=%s" % (arr.shape, np.round(arr.ravel()[:3], 4)))
except Exception as e:
    step("   失败: %s" % str(e)[:180])

step("")
step("T2: setPositions(存储的 IK 值) 后再取标记点世界坐标, 与观测比")
try:
    skel.setPositions(gt)
    wp = np.asarray(skel.getMarkerWorldPositions(mk), dtype=float).reshape(len(mk), 3)
    tgt = np.array([t for _, _, t in mk])
    d = np.linalg.norm(wp - tgt, axis=1)
    step("   标记点残差: 均值 %.5f m  最大 %.5f m" % (d.mean(), d.max()))
    step("   -> 存储 IK 解算出的标记点位置与观测的差 (若很小则模型/标记定义自洽)")
except Exception as e:
    step("   失败: %s" % str(e)[:180])

step("")
step("T3: fitMarkersToWorldPositions(mk, 20)")
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    t0 = time.time()
    skel.fitMarkersToWorldPositions(mk, 20)
    dt = time.time() - t0
    p = skel.getPositions()
    err = np.abs(p - gt)
    step("   ok 用时 %.2fs  与存储IK 最大差=%.5f rad (%.3f deg)  中位=%.5f"
         % (dt, err.max(), np.degrees(err.max()), np.median(err)))
    for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r", "pelvis_ty", "pelvis_tx"):
        k = dn.index(jn)
        step("      %-16s mine=%9.5f  stored=%9.5f  diff=%8.5f" % (jn, p[k], gt[k], p[k]-gt[k]))
except Exception as e:
    step("   失败: %s" % str(e)[:200])

step("DONE")
