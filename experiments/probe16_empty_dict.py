#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe16_empty_dict.py — 关键诊断: 空的 markersMap 是否也段错误
================================================================================
若空 dict 也崩 -> 段错误发生在 pybind11 参数转换/返回阶段, 与数据无关
若空 dict 正常 -> 段错误在算法内部 (数据相关)
这个区分将决定"是否需要重新编译整个库"。
"""
import os, re, sys, faulthandler
faulthandler.enable()
import numpy as np
import nimblephysics as nimble

p = sys.argv[1] if len(sys.argv) > 1 else "."

print("=== 用内置模型测试空 dict ===", flush=True)
of = nimble.models.RajagopalHumanBodyModel()
skel = of.skeleton
print("dofs=%d bodies=%d markersMap=%d" % (skel.getNumDofs(), skel.getNumBodyNodes(),
                                          len(of.markersMap)), flush=True)

print("\nT1: convertMarkerMap({})", flush=True)
try:
    r = skel.convertMarkerMap({})
    print("  -> OK, type=%s len=%s" % (type(r).__name__, len(r) if hasattr(r, '__len__') else '-'), flush=True)
except Exception as e:
    print("  -> 异常: %s" % str(e)[:150], flush=True)

print("\nT2: getMarkerMapWorldPositions({})", flush=True)
try:
    r = skel.getMarkerMapWorldPositions({})
    print("  -> OK, type=%s" % type(r).__name__, flush=True)
except Exception as e:
    print("  -> 异常: %s" % str(e)[:150], flush=True)

print("\nT3: getMarkerWorldPositions([])", flush=True)
try:
    r = skel.getMarkerWorldPositions([])
    print("  -> OK, type=%s" % type(r).__name__, flush=True)
except Exception as e:
    print("  -> 异常: %s" % str(e)[:150], flush=True)

print("\nT4: fitMarkersToWorldPositions([], 1)", flush=True)
try:
    skel.fitMarkersToWorldPositions([], 1)
    print("  -> OK", flush=True)
except Exception as e:
    print("  -> 异常: %s" % str(e)[:150], flush=True)

print("\nT5: convertMarkerMap 用 1 项 (取自内置 markersMap)", flush=True)
k0 = list(of.markersMap.keys())[0]
one = {k0: of.markersMap[k0]}
print("  键=%s, val 类型=%s, val[0] 类型=%s" % (k0, type(one[k0]).__name__, type(one[k0][0]).__name__), flush=True)
try:
    r = skel.convertMarkerMap(one)
    print("  -> OK, len=%s" % (len(r) if hasattr(r, '__len__') else '-'), flush=True)
except Exception as e:
    print("  -> 异常: %s" % str(e)[:150], flush=True)

print("\nDONE", flush=True)
