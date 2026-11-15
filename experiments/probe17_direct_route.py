#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe17_direct_route.py — 绕开 convertMarkerMap, 直接用 getMarkerWorldPositions
================================================================================
根因: convertMarkerMap() 第 6539 行 cwiseQuotient(pair.second.first->getScale())
      解引用**输入** map 里的 BodyNode*, 而 b3d 的 markersMap 指针悬空 -> 段错误。
      空 map 不崩因为循环不执行。

getMarkerWorldPositions() (Skeleton.cpp 6557) 只解引用**骨架自己的** body。
本脚本: 用骨架自己的 BodyNode + 从 markersMap 抄来的 body 名与偏移, 直接调用。
"""
import os, re, sys, faulthandler
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if os.name == "nt"
     else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")

s = nimble.biomechanics.SubjectOnDisk(p)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
dn = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
      for i in range(skel.getNumBodyNodes())}
step("skel dofs=%d bodies=%d" % (skel.getNumDofs(), skel.getNumBodyNodes()))

fr = s.readFrames(0, 0, 3, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs = {str(q[0]).strip(): np.asarray(q[1], dtype=float).ravel()[:3]
       for q in fr[0].markerObservations}
gt = np.array(fr[0].processingPasses[0].pos)
step("obs=%d" % len(obs))

# 关键: 用骨架自己的 body 重建 (不调 convertMarkerMap)
mk_map = {}
for mn, val in of.markersMap.items():
    bn = val[0].getName()
    if bn in bl:
        mk_map[mn] = (bl[bn], np.asarray(val[1], dtype=float).ravel()[:3].copy())
step("重建 map = %d 项" % len(mk_map))

# ---- T1: 二元组列表 (无目标) ----
mk_pairs = list(mk_map.values())
step("")
step("T1: getMarkerWorldPositions(二元组列表, %d 项)" % len(mk_pairs))
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    wp = skel.getMarkerWorldPositions(mk_pairs)
    arr = np.asarray(wp, dtype=float)
    step("   OK! shape=%s  首3=%s" % (arr.shape, np.round(arr.ravel()[:3], 4)))
except Exception as e:
    step("   失败: %s" % str(e)[:180])

# ---- T2: 三元组列表 (含目标坐标) ----
mk_trip = [(b, o, obs[mn]) for mn, (b, o) in mk_map.items() if mn in obs]
step("")
step("T2: getMarkerWorldPositions(三元组列表, %d 项)" % len(mk_trip))
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    wp = skel.getMarkerWorldPositions(mk_trip)
    arr = np.asarray(wp, dtype=float)
    step("   OK! shape=%s" % (arr.shape,))
except Exception as e:
    step("   失败: %s" % str(e)[:180])

# ---- T3: 关键验证 — 用存储 IK 值算标记点世界坐标, 与观测比 ----
step("")
step("T3: 用存储的 IK 值算标记点世界坐标, 与观测目标比较")
try:
    skel.setPositions(gt)
    wp = np.asarray(skel.getMarkerWorldPositions(mk_pairs), dtype=float).reshape(len(mk_pairs), 3)
    names = list(mk_map.keys())
    tgt = np.array([obs[n] for n in names])
    d = np.linalg.norm(wp - tgt, axis=1)
    step("   标记点残差: 均值 %.5f m  中位 %.5f  最大 %.5f" % (d.mean(), np.median(d), d.max()))
    order = np.argsort(-d)
    step("   残差最大的 5 个标记点:")
    for i in order[:5]:
        step("      %-22s %.5f m" % (names[i], d[i]))
    step("   -> 若残差很小(<1cm), 说明存储 IK 解与标记点几何自洽")
except Exception as e:
    step("   失败: %s" % str(e)[:200])

# ---- T4: 真正做 IK ----
step("")
step("T4: fitMarkersToWorldPositions(三元组, 200 迭代)")
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    import time
    t0 = time.time()
    skel.fitMarkersToWorldPositions(mk_trip, 200)
    dt = time.time() - t0
    pp = skel.getPositions()
    err = np.abs(pp - gt)
    step("   OK! 用时 %.2fs" % dt)
    step("   与存储IK 最大差 = %.5f rad (%.3f deg), 中位 = %.5f"
         % (err.max(), np.degrees(err.max()), np.median(err)))
    for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r", "pelvis_ty", "pelvis_tx"):
        k = dn.index(jn)
        step("      %-16s mine=%9.5f  stored=%9.5f  diff=%8.5f" % (jn, pp[k], gt[k], pp[k]-gt[k]))
except Exception as e:
    step("   失败: %s" % str(e)[:200])

step("DONE")
