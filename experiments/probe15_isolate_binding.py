#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe15_isolate_binding.py — 隔离: 标记点 API 是普遍失效还是 b3d 骨架特有
================================================================================
T-A: 用 nimblephysics 内置模型, 自造 markersMap, 调 convertMarkerMap
T-B: 用 b3d 骨架, 同样调用
两个测试各自独立进程。
"""
import os, re, sys, faulthandler
faulthandler.enable()
import numpy as np
import nimblephysics as nimble

WHICH = sys.argv[1] if len(sys.argv) > 1 else "A"
print("TEST=%s" % WHICH, flush=True)

if WHICH == "A":
    of = nimble.models.RajagopalHumanBodyModel()
    skel = of.skeleton
    print("内置模型: dofs=%d bodies=%d markersMap=%d"
          % (skel.getNumDofs(), skel.getNumBodyNodes(), len(of.markersMap)), flush=True)
    # 用内置模型的 markersMap 直接调 (官方用法)
    try:
        conv = skel.convertMarkerMap(of.markersMap)
        print("convertMarkerMap(内置 markersMap) -> OK, %d 项" % len(conv), flush=True)
    except Exception as e:
        print("convertMarkerMap(内置) 失败: %s" % str(e)[:160], flush=True)

    # 再试 getMarkerWorldPositions
    try:
        bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
              for i in range(skel.getNumBodyNodes())}
        mk = [(bl[val[0].getName()], np.asarray(val[1], dtype=float).ravel()[:3],
               np.zeros(3)) for mn, val in of.markersMap.items() if val[0].getName() in bl]
        skel.setPositions(np.zeros(skel.getNumDofs()))
        wp = skel.getMarkerWorldPositions(mk)
        print("getMarkerWorldPositions(内置, %d) -> OK shape=%s"
              % (len(mk), np.asarray(wp).shape), flush=True)
    except Exception as e:
        print("getMarkerWorldPositions(内置) 失败: %s" % str(e)[:160], flush=True)

elif WHICH == "B":
    WIN = os.name == "nt"
    p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if WIN
         else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")
    s = nimble.biomechanics.SubjectOnDisk(p)
    of = s.readOpenSimFile(0, "", True)
    skel = of.skeleton
    print("b3d 模型: dofs=%d bodies=%d markersMap=%d"
          % (skel.getNumDofs(), skel.getNumBodyNodes(), len(of.markersMap)), flush=True)
    try:
        conv = skel.convertMarkerMap(of.markersMap)
        print("convertMarkerMap(b3d markersMap) -> OK, %d 项" % len(conv), flush=True)
    except Exception as e:
        print("convertMarkerMap(b3d) 失败: %s" % str(e)[:160], flush=True)

elif WHICH == "C":
    # 关键对照: b3d 骨架 + 内置模型的 markersMap (body 名应兼容)
    WIN = os.name == "nt"
    p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if WIN
         else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")
    s = nimble.biomechanics.SubjectOnDisk(p)
    of_b = s.readOpenSimFile(0, "", True)
    skel = of_b.skeleton
    of_m = nimble.models.RajagopalHumanBodyModel()
    print("b3d skel: bodies=%s" % [skel.getBodyNode(i).getName()
                                   for i in range(skel.getNumBodyNodes())], flush=True)
    print("内置 markersMap body 名: %s"
          % sorted({v[0].getName() for v in of_m.markersMap.values()}), flush=True)
    try:
        conv = skel.convertMarkerMap(of_m.markersMap)
        print("convertMarkerMap(内置 map on b3d skel) -> OK, %d 项" % len(conv), flush=True)
    except Exception as e:
        print("convertMarkerMap(内置 on b3d) 失败: %s" % str(e)[:160], flush=True)

print("DONE", flush=True)
