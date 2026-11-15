#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe9_ik_fix.py — 用 of.skeleton 直接访问, 避开失效的 body 指针
================================================================================
假设: readOpenSimFile 返回的 OpenSimFile 里, 用 .skeleton 属性取骨架会导致
      markersMap 中的 Body 指针失效。改为让 OpenSimFile 内部方法构造。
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

# 用 readSkel 而非 readOpenSimFile
step("try readSkel")
skel = None
for desc, call in (
    ("readSkel(0)", lambda: s.readSkel(0)),
    ("readSkel(0, '', True)", lambda: s.readSkel(0, "", True)),
):
    try:
        skel = call()
        step("  %s -> ok, type=%s" % (desc, type(skel).__name__))
        break
    except Exception as e:
        step("  %s -> 失败: %s" % (desc, str(e)[:130]))

if skel is None:
    step("readSkel 不可用, 回退 readOpenSimFile")
    of = s.readOpenSimFile(0, "", True)
    skel = of.skeleton
    step("  of.skeleton type=%s" % type(skel).__name__)

step("skel dofs=%d bodies=%d" % (skel.getNumDofs(), skel.getNumBodyNodes()))
step("skel.getNumMarkers() = %s" % skel.getNumMarkers())

# 关键: 用 skel.getMarker* 系列, 而不是 markersMap
step("试 skel.getMarkerWorldPositions 用 markersMap (同一骨架?)")
of = s.readOpenSimFile(0, "", True)
skel2 = of.skeleton
step("  skel2 dofs=%d markers=%s" % (skel2.getNumDofs(), skel2.getNumMarkers()))
step("  skel is skel2 ? %s" % (skel is skel2))

fr = s.readFrames(0, 0, 2, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3]
       for p in fr[0].markerObservations}
step("obs=%d" % len(obs))

# 直接用 skel2 (刚取的) 构造
mk = []
for mn, val in of.markersMap.items():
    if mn in obs:
        mk.append((val[0], np.asarray(val[1], dtype=float).ravel()[:3], obs[mn]))
step("mk=%d" % len(mk))

skel2.setPositions(np.zeros(skel2.getNumDofs()))
step("setPositions ok")

step("getMarkerWorldPositions(mk)  [注意: 不改用 map 方法]")
try:
    wp = skel2.getMarkerWorldPositions(mk)
    arr = np.asarray(wp, dtype=float)
    step("  ok shape=%s 首3=%s" % (arr.shape, np.round(arr.ravel()[:3], 4)))
except Exception as e:
    step("  失败: %s" % str(e)[:200])

step("fitMarkersToWorldPositions(mk, 1)")
try:
    skel2.fitMarkersToWorldPositions(mk, 1)
    p = skel2.getPositions()
    dn = [skel2.getDofByIndex(i).getName() for i in range(skel2.getNumDofs())]
    step("  ok knee=%.5f" % p[dn.index("knee_angle_r")])
except Exception as e:
    step("  失败: %s" % str(e)[:200])

step("DONE")
