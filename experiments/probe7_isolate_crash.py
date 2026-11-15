#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe7_isolate_crash.py — 定位段错误发生的确切步骤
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

def step(msg):
    print("STEP: %s" % msg, flush=True)

step("import nimblephysics")
import nimblephysics as nimble
step("imported")

step("open SubjectOnDisk")
s = nimble.biomechanics.SubjectOnDisk(B3D)
step("opened: trials=%d" % s.getNumTrials())

step("readOpenSimFile")
osim = s.readOpenSimFile(0, "", True)
step("osim ok, markersMap=%d" % len(osim.markersMap))

skel = osim.skeleton
step("skel: dofs=%d bodies=%d mass=%.1f" % (skel.getNumDofs(), skel.getNumBodyNodes(), skel.getMass()))
dofnames = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
step("dof names ok")

step("readFrames (sensor + passes)")
fr = s.readFrames(0, 0, 3, stride=1, includeSensorData=True, includeProcessingPasses=True)
step("frames=%d" % len(fr))

step("build markers")
obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3]
       for p in fr[0].markerObservations}
markers = []
for mname, val in osim.markersMap.items():
    body, off = val[0], np.asarray(val[1], dtype=float).ravel()[:3]
    if mname in obs:
        markers.append((body, off, obs[mname]))
step("markers=%d" % len(markers))

step("getMarkerMapWorldPositions (只读, 不求解)")
try:
    cur = skel.getMarkerMapWorldPositions(osim.markersMap)
    step("getMarkerMapWorldPositions ok, type=%s len=%s" % (type(cur).__name__, len(cur) if hasattr(cur,'__len__') else '-'))
except Exception as e:
    step("getMarkerMapWorldPositions 失败: %s" % str(e)[:150])

step("setPositions(zeros)")
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    step("setPositions ok -> %s" % np.round(skel.getPositions()[:3], 4))
except Exception as e:
    step("setPositions 失败: %s" % str(e)[:150])

step("getMarkerWorldPositions(markers)")
try:
    wp = skel.getMarkerWorldPositions(markers)
    step("getMarkerWorldPositions ok, type=%s" % type(wp).__name__)
    if isinstance(wp, list) and wp:
        step("  首个 = %s" % np.round(np.asarray(wp[0], dtype=float).ravel()[:3], 4))
except Exception as e:
    step("getMarkerWorldPositions 失败: %s" % str(e)[:150])

step("fitMarkersToWorldPositions(1 次迭代)")
try:
    skel.fitMarkersToWorldPositions(markers, 1)
    step("fit 1 iter ok -> knee=%.5f" % skel.getPositions()[dofnames.index("knee_angle_r")])
except Exception as e:
    step("fit 失败: %s" % str(e)[:200])

step("DONE")
