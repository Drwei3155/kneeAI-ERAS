#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe20_mf_signature.py — 取 MarkerFitter 构造器完整签名, 并逐个尝试变体
================================================================================
"""
import os, sys, faulthandler
faulthandler.enable()
import numpy as np
import nimblephysics as nimble

print("=== MarkerFitter 构造器候选签名 ===", flush=True)
MF = nimble.biomechanics.MarkerFitter
# 用空参数调用以触发错误信息 (不崩, 因为参数转换失败在前)
try:
    MF()
except Exception as e:
    msg = str(e)
    print(msg[:1600], flush=True)

print("\n=== MarkerFitterState / MarkerInitialization 等其他入口 ===", flush=True)
for cls in ("MarkerInitialization", "MarkerFitterState", "InitialMarkerFitParams",
            "OpenSimScaleAndMarkerOffsets", "MarkerTrace", "LabelledMarkers"):
    c = getattr(nimble.biomechanics, cls, None)
    if c is None:
        continue
    try:
        c()
        print("  %-28s 可无参构造" % cls, flush=True)
    except Exception as e:
        print("  %-28s %s" % (cls, str(e)[:300].replace("\n", " ")), flush=True)
