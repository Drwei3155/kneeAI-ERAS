#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe14_official_route.py — 按官方模式重建 markersMap 并跑 IK
================================================================================
官方 (python/research/marker_fit/marker_fit_api.py):
    skel = osim.skeleton
    converted = skel.convertMarkerMap(markerSet.markersMap)
    mocap = nimble.MarkerMocap(skel, converted)

我们的问题: b3d 的 of.markersMap 里 Body 指针悬空 -> 直接传必然崩。
做法: 按 body 名 + 局部偏移, 手工重建一个 {name: (skel 的 body, offset)} 字典,
      再交给 convertMarkerMap / MarkerMocap。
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
def step(m): print(m, flush=True)

s = nimble.biomechanics.SubjectOnDisk(B3D)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
dn = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i) for i in range(skel.getNumBodyNodes())}
step("skel dofs=%d bodies=%d" % (skel.getNumDofs(), skel.getNumBodyNodes()))

fr = s.readFrames(0, 0, 3, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3]
       for p in fr[0].markerObservations}
gt = np.array(fr[0].processingPasses[0].pos)

# 按名重建 markersMap (用骨架自己的 body 对象)
rebuilt = {}
for mn, val in of.markersMap.items():
    bn = val[0].getName()
    if bn in bl:
        rebuilt[mn] = (bl[bn], np.asarray(val[1], dtype=float).ravel()[:3].copy())
step("重建 markersMap = %d 项 (body 均为本骨架对象)" % len(rebuilt))

step("")
step("T1: skel.convertMarkerMap(重建的 markersMap)")
converted = None
try:
    converted = skel.convertMarkerMap(rebuilt)
    step("   ok, %d 项; 示例 %s -> %s" % (
        len(converted), list(converted)[0],
        type(converted[list(converted)[0]][0]).__name__))
except Exception as e:
    step("   失败: %s" % str(e)[:180])

if converted:
    step("")
    step("T2: getMarkerWorldPositions 用 convertMarkerMap 的二元组 + 观测目标")
    mk = []
    for mn, (b, off) in converted.items():
        if mn in obs:
            mk.append((b, off, obs[mn]))
    step("   mk=%d" % len(mk))
    try:
        skel.setPositions(np.zeros(skel.getNumDofs()))
        wp = np.asarray(skel.getMarkerWorldPositions(mk), dtype=float)
        step("   ok shape=%s 首3=%s" % (wp.shape, np.round(wp.ravel()[:3], 4)))
    except Exception as e:
        step("   失败: %s" % str(e)[:180])

    step("")
    step("T3: fitMarkersToWorldPositions(mk, 50)")
    try:
        skel.setPositions(np.zeros(skel.getNumDofs()))
        t0 = time.time()
        skel.fitMarkersToWorldPositions(mk, 50)
        dt = time.time() - t0
        p = skel.getPositions()
        err = np.abs(p - gt)
        step("   ok 用时 %.2fs 与存储IK 最大差=%.5f rad (%.3f deg) 中位=%.5f"
             % (dt, err.max(), np.degrees(err.max()), np.median(err)))
        for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r", "pelvis_ty"):
            k = dn.index(jn)
            step("      %-16s mine=%9.5f stored=%9.5f diff=%8.5f" % (jn, p[k], gt[k], p[k]-gt[k]))
    except Exception as e:
        step("   失败: %s" % str(e)[:200])
else:
    step("")
    step("T2': 直接用重建的二元组 (不经 convertMarkerMap)")
    mk2 = []
    for mn, (b, off) in rebuilt.items():
        if mn in obs:
            mk2.append((b, off, obs[mn]))
    try:
        skel.setPositions(np.zeros(skel.getNumDofs()))
        wp = np.asarray(skel.getMarkerWorldPositions(mk2), dtype=float)
        step("   ok shape=%s" % (wp.shape,))
    except Exception as e:
        step("   失败: %s" % str(e)[:180])

step("DONE")
