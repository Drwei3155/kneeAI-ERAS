#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe8_ik_route.py — 绕开 getMarkerMapWorldPositions 的段错误, 寻找可用路径
================================================================================
已知: getMarkerMapWorldPositions 段错误。
候选:
  A. getMarkerWorldPositions(list_of_tuples)
  B. convertMarkerMap 后再调用
  C. fitMarkersToWorldPositions(list_of_tuples)
"""
import os, re, sys, faulthandler
faulthandler.enable()
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

B3D = _p(r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d")
import nimblephysics as nimble

def step(m): print("STEP: %s" % m, flush=True)

s = nimble.biomechanics.SubjectOnDisk(B3D)
osim = s.readOpenSimFile(0, "", True)
skel = osim.skeleton
dofnames = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
fr = s.readFrames(0, 0, 3, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3]
       for p in fr[0].markerObservations}

# 三种构造方式
mk_tuples = []
for mn, val in osim.markersMap.items():
    if mn in obs:
        mk_tuples.append((val[0], np.asarray(val[1], dtype=float).ravel()[:3], obs[mn]))
step("mk_tuples = %d" % len(mk_tuples))

# 也试试 (Body, offset) 二元组
mk_pairs = [(val[0], np.asarray(val[1], dtype=float).ravel()[:3])
            for mn, val in osim.markersMap.items() if mn in obs]
step("mk_pairs = %d" % len(mk_pairs))

print()
step("A1: convertMarkerMap(markersMap)")
try:
    cm = skel.convertMarkerMap(osim.markersMap)
    step("   ok, type=%s len=%s" % (type(cm).__name__, len(cm) if hasattr(cm, '__len__') else '-'))
    if isinstance(cm, dict):
        k0 = list(cm.keys())[0]
        step("   key0=%r val0 type=%s" % (str(k0)[:60], type(cm[k0]).__name__))
except Exception as e:
    step("   失败: %s" % str(e)[:180])

print()
step("A2: setPositions(zeros)")
skel.setPositions(np.zeros(skel.getNumDofs()))
step("   ok")

print()
step("B: getMarkerWorldPositions(mk_tuples)")
try:
    wp = skel.getMarkerWorldPositions(mk_tuples)
    step("   ok, type=%s" % type(wp).__name__)
    arr = np.asarray(wp, dtype=float)
    step("   shape=%s 首3=%s" % (arr.shape, np.round(arr.ravel()[:3], 4)))
except Exception as e:
    step("   失败: %s" % str(e)[:180])

print()
step("C: fitMarkersToWorldPositions(mk_tuples, 1)")
try:
    skel.fitMarkersToWorldPositions(mk_tuples, 1)
    p = skel.getPositions()
    step("   ok, knee=%.5f rad" % p[dofnames.index("knee_angle_r")])
except Exception as e:
    step("   失败: %s" % str(e)[:200])

print()
step("D: fitMarkersToWorldPositions(mk_tuples, 20)")
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    skel.fitMarkersToWorldPositions(mk_tuples, 20)
    p = skel.getPositions()
    gt = np.array(fr[0].processingPasses[0].pos)
    err = np.abs(p - gt)
    step("   ok, 与存储IK 最大差=%.5f rad (%.3f deg) 中位=%.5f"
         % (err.max(), np.degrees(err.max()), np.median(err)))
    for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r", "pelvis_ty"):
        k = dofnames.index(jn)
        step("      %-16s mine=%9.5f stored=%9.5f diff=%8.5f" % (jn, p[k], gt[k], p[k]-gt[k]))
except Exception as e:
    step("   失败: %s" % str(e)[:200])

step("DONE")
