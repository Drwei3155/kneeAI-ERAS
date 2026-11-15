#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_test_marker_api.py — numpy 修复后, 直接测试标记点 API 是否可用
================================================================================
若 getMarkerWorldPositions / JacobianWrtJointPositions 可用, 即可自写 IK:
    残差 r = markerWorldPositions(q) - target
    J     = d(markerWorld)/dq
    q    <- q - (J^T J + λI)^-1 J^T r
"""
import os, sys, faulthandler, time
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

# 用骨架自身 body 重建 (3,1) 偏移的 map
mm = {}
for k, v in of.markersMap.items():
    bn = v[0].getName()
    if bn in bl:
        mm[k] = (bl[bn], np.asarray(v[1], dtype=float).reshape(3, 1))
step("重建 map = %d 项" % len(mm))

pairs = [(b, o) for b, o in mm.values()]
trips = [(b, o, np.zeros((3, 1))) for b, o in mm.values()]

step("")
step("=== T1: getMarkerWorldPositions(pairs) ===")
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    wp = np.asarray(skel.getMarkerWorldPositions(pairs), dtype=float)
    step("   OK! shape=%s 首3=%s" % (wp.shape, np.round(wp.ravel()[:3], 4)))
except Exception as e:
    step("   失败: %s" % str(e)[:170])

step("")
step("=== T2: getMarkerWorldPositions(trips) ===")
try:
    wp = np.asarray(skel.getMarkerWorldPositions(trips), dtype=float)
    step("   OK! shape=%s" % (wp.shape,))
except Exception as e:
    step("   失败: %s" % str(e)[:170])

step("")
step("=== T3: JacobianWrtJointPositions(pairs) ===")
try:
    J = np.asarray(skel.getMarkerWorldPositionsJacobianWrtJointPositions(pairs), dtype=float)
    step("   OK! shape=%s" % (J.shape,))
except Exception as e:
    step("   失败: %s" % str(e)[:170])

step("")
step("=== T4: 用存储 IK 值算标记点残差 (检验模型与标记点自洽性) ===")
try:
    fr = s.readFrames(0, 0, 2, stride=1, includeSensorData=True, includeProcessingPasses=True)
    gt = np.array(fr[0].processingPasses[0].pos)
    skel.setPositions(gt)
    wp = np.asarray(skel.getMarkerWorldPositions(pairs), dtype=float).reshape(len(pairs), 3)
    names = list(mm.keys())
    obs = {str(q[0]).strip(): np.asarray(q[1], dtype=float).ravel()[:3]
           for q in fr[0].markerObservations}
    tgt = np.array([obs[n] for n in names])
    d = np.linalg.norm(wp - tgt, axis=1)
    step("   标记点残差: 均值 %.5f m  中位 %.5f  最大 %.5f" % (d.mean(), np.median(d), d.max()))
    step("   (若 <1cm, 说明 AddBiomechanics 的 IK 与标记点几何高度自洽)")
    o = np.argsort(-d)
    for i in o[:5]:
        step("      %-22s %.5f m" % (names[i], d[i]))
except Exception as e:
    step("   失败: %s" % str(e)[:200])
step("DONE")
