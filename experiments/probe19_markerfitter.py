#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe19_markerfitter.py — 验证 biomechanics.MarkerFitter 是否可用 (可能免编译)
================================================================================
已证: dynamics Skeleton 的标记点 API 不可用 (内置模型也崩)。
候选: biomechanics.MarkerFitter 是官方示例与 AddBiomechanics 实际使用的入口,
      属于另一套绑定, 可能不受同一缺陷影响。
"""
import os, sys, faulthandler, inspect
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if os.name == "nt"
     else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")

step("=== A. 用内置模型测 MarkerFitter (完全排除 b3d) ===")
of = nimble.models.RajagopalHumanBodyModel()
skel = of.skeleton
step("  内置模型 dofs=%d bodies=%d markersMap=%d"
     % (skel.getNumDofs(), skel.getNumBodyNodes(), len(of.markersMap)))

MF = nimble.biomechanics.MarkerFitter
step("  MarkerFitter 可用方法: %s"
     % [x for x in dir(MF) if not x.startswith("_")][:30])

mf = None
for desc, args in (("MarkerFitter(skel)", (skel,)),
                   ("MarkerFitter(skel, markersMap)", (skel, of.markersMap))):
    try:
        mf = MF(*args)
        step("  %s -> OK" % desc)
        break
    except Exception as e:
        step("  %s -> 失败: %s" % (desc, str(e)[:160]))

if mf is not None:
    step("")
    step("  >>> 调用 getNumMarkers()")
    try:
        n = mf.getNumMarkers()
        step("      OK! 标记点数 = %d" % n)
    except Exception as e:
        step("      失败: %s" % str(e)[:160])

    step("")
    step("  >>> 调用 getMarkerWorldPositions()")
    try:
        wp = mf.getMarkerWorldPositions()
        arr = np.asarray(wp, dtype=float)
        step("      OK! shape=%s 首3=%s" % (arr.shape, np.round(arr.ravel()[:3], 4)))
    except Exception as e:
        step("      失败: %s" % str(e)[:160])

step("")
step("=== B. 若 A 成功, 换 b3d 模型 ===")
if mf is not None:
    s = nimble.biomechanics.SubjectOnDisk(p)
    ofb = s.readOpenSimFile(0, "", True)
    skelb = ofb.skeleton
    step("  b3d 模型 dofs=%d bodies=%d markersMap=%d"
         % (skelb.getNumDofs(), skelb.getNumBodyNodes(), len(ofb.markersMap)))
    mfb = None
    for desc, args in (("MarkerFitter(b3d skel, b3d markersMap)", (skelb, ofb.markersMap)),
                       ("MarkerFitter(b3d skel)", (skelb,))):
        try:
            mfb = MF(*args)
            step("  %s -> OK" % desc)
            break
        except Exception as e:
            step("  %s -> 失败: %s" % (desc, str(e)[:160]))
    if mfb is not None:
        try:
            step("  getNumMarkers() = %s" % mfb.getNumMarkers())
        except Exception as e:
            step("  getNumMarkers 失败: %s" % str(e)[:150])
        try:
            wp = np.asarray(mfb.getMarkerWorldPositions(), dtype=float)
            step("  getMarkerWorldPositions() OK shape=%s" % (wp.shape,))
        except Exception as e:
            step("  getMarkerWorldPositions 失败: %s" % str(e)[:150])

step("DONE")
