#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe21_mf_variants.py — 逐个测试 MarkerFitter 构造变体 (每变体独立进程)
================================================================================
用法: probe21_mf_variants.py <variant>
  empty      : MarkerFitter(builtin_skel, {})
  builtin    : MarkerFitter(builtin_skel, builtin_markersMap)
  colvec     : 同上, 但 offset 用 (3,1) 形状
  b3d_empty  : MarkerFitter(b3d_skel, {})
  b3d_map    : MarkerFitter(b3d_skel, b3d_markersMap)
  b3d_rebuilt: MarkerFitter(b3d_skel, 用骨架自身 body 重建的 map, (3,1))
"""
import os, sys, faulthandler
faulthandler.enable()
import numpy as np
import nimblephysics as nimble

V = sys.argv[1] if len(sys.argv) > 1 else "empty"
print("VARIANT=%s" % V, flush=True)
MF = nimble.biomechanics.MarkerFitter

def colvec(a):
    return np.asarray(a, dtype=float).reshape(3, 1)

if V in ("empty", "builtin", "colvec"):
    of = nimble.models.RajagopalHumanBodyModel()
    skel = of.skeleton
    if V == "empty":
        mm = {}
    elif V == "builtin":
        mm = {k: (v[0], np.asarray(v[1], dtype=float).ravel()[:3]) for k, v in of.markersMap.items()}
    else:
        mm = {k: (v[0], colvec(v[1])) for k, v in of.markersMap.items()}
    print("  skel dofs=%d, mm=%d 项, offset 形状=%s"
          % (skel.getNumDofs(), len(mm),
             (np.asarray(list(mm.values())[0][1]).shape if mm else "n/a")), flush=True)
else:
    p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if os.name == "nt"
         else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")
    s = nimble.biomechanics.SubjectOnDisk(p)
    ofb = s.readOpenSimFile(0, "", True)
    skel = ofb.skeleton
    if V == "b3d_empty":
        mm = {}
    elif V == "b3d_map":
        mm = {k: (v[0], colvec(v[1])) for k, v in ofb.markersMap.items()}
    else:
        bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
              for i in range(skel.getNumBodyNodes())}
        mm = {}
        for k, v in ofb.markersMap.items():
            bn = v[0].getName()
            if bn in bl:
                mm[k] = (bl[bn], colvec(v[1]))
    print("  b3d skel dofs=%d, mm=%d 项" % (skel.getNumDofs(), len(mm)), flush=True)

print("  constructing MarkerFitter ...", flush=True)
mf = MF(skel, mm)
print("  -> 构造成功!", flush=True)
print("  getNumMarkers() = %s" % mf.getNumMarkers(), flush=True)
try:
    wp = np.asarray(mf.getMarkerWorldPositions(), dtype=float)
    print("  getMarkerWorldPositions() OK shape=%s 首3=%s"
          % (wp.shape, np.round(wp.ravel()[:3], 4)), flush=True)
except Exception as e:
    print("  getMarkerWorldPositions 失败: %s" % str(e)[:150], flush=True)
print("DONE", flush=True)
