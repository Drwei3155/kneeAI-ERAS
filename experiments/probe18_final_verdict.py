#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe18_final_verdict.py — 最终判定: 标记点 API 是否对任何输入都失效
================================================================================
用 nimblephysics **内置模型** + **它自己的 Body 对象** + **它自己的 markersMap**,
完全排除 b3d 因素。若仍段错误 => 该 wheel 的标记点绑定彻底不可用, 必须重编译。
"""
import sys, faulthandler
faulthandler.enable()
import numpy as np
import nimblephysics as nimble

print("nimblephysics:", getattr(nimble, "__version__", "?"), flush=True)
of = nimble.models.RajagopalHumanBodyModel()
skel = of.skeleton
print("内置模型 dofs=%d bodies=%d markersMap=%d markers=%s"
      % (skel.getNumDofs(), skel.getNumBodyNodes(), len(of.markersMap),
         skel.getNumMarkers()), flush=True)

bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
      for i in range(skel.getNumBodyNodes())}

# 用内置模型自己的 markersMap + 它自己的 body
pairs = []
for mn, val in of.markersMap.items():
    bn = val[0].getName()
    if bn in bl:
        pairs.append((bl[bn], np.asarray(val[1], dtype=float).ravel()[:3].copy()))
print("构造 pairs = %d" % len(pairs), flush=True)

skel.setPositions(np.zeros(skel.getNumDofs()))
print("\n>>> calling getMarkerWorldPositions(pairs) ...", flush=True)
wp = skel.getMarkerWorldPositions(pairs)
arr = np.asarray(wp, dtype=float)
print("    OK!  shape=%s  首3=%s" % (arr.shape, np.round(arr.ravel()[:3], 4)), flush=True)

# 若上面没崩, 再试三元组与 fit
trips = [(b, o, np.zeros(3)) for b, o in pairs]
print("\n>>> getMarkerWorldPositions(trips) ...", flush=True)
wp2 = skel.getMarkerWorldPositions(trips)
print("    OK! shape=%s" % (np.asarray(wp2).shape,), flush=True)

print("\n>>> fitMarkersToWorldPositions(trips, 5) ...", flush=True)
skel.fitMarkersToWorldPositions(trips, 5)
print("    OK! knee=%.5f" % skel.getPositions()[0], flush=True)

print("\nDONE — 标记点 API 可用", flush=True)
