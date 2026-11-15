#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_geometry_fix.py — 用 ignoreGeometry=False 加载模型, 修 getHeight=0
================================================================================
"""
import os, sys, faulthandler, time
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

os.environ["NIMBLE_IGNORE_GEOMETRY"] = "0"

# b3d 同目录下的 Geometry 文件夹是否存在?
b3ddir = (r"E:\muscle\ke9.0\open source data\AB06" if os.name == "nt"
          else "/mnt/e/muscle/ke9.0/open source data/AB06")
step("b3d 目录: %s" % b3ddir)
try:
    ents = sorted(os.listdir(b3ddir))
    step("  内容: %s" % ents[:12])
    geo = os.path.join(b3ddir, "Geometry")
    if os.path.isdir(geo):
        vtp = [f for f in os.listdir(geo) if f.endswith((".vtp", ".ply", ".obj", ".stl"))]
        step("  Geometry/: %d 网格文件, 例 %s" % (len(vtp), vtp[:5]))
        step("  -> 用 geometryFolder 指向它")
        geofolder = geo
    else:
        step("  Geometry/ 不存在 -> 需要 OpenSim 默认几何库")
        geofolder = ""
except Exception as e:
    step("  列目录失败: %s" % e)
    geofolder = ""

p = os.path.join(b3ddir, "AB06_split0.b3d")
s = nimble.biomechanics.SubjectOnDisk(p)

for desc, args in (
    ("readOpenSimFile(0, Geometry, False)", (0, geofolder, False)),
    ("readOpenSimFile(0, '', False)", (0, "", False)),
    ("readOpenSimFile(0, Geometry)", (0, geofolder)),
):
    step("")
    step(">>> %s" % desc)
    try:
        of = s.readOpenSimFile(*args)
        skel = of.skeleton
        skel.setPositions(np.zeros(skel.getNumDofs()))
        h0 = skel.getHeight(skel.getPositions())
        step("    OK! getHeight(zeros) = %.4f m" % h0)
        # 用存储 IK 位姿再测
        fr = s.readFrames(0, 0, 2, stride=1, includeSensorData=True,
                          includeProcessingPasses=True)
        gt = np.array(fr[0].processingPasses[0].pos)
        skel.setPositions(gt)
        h1 = skel.getHeight(skel.getPositions())
        step("    getHeight(stored IK) = %.4f m" % h1)
        step("    -> 该加载方式可用")
        break
    except Exception as e:
        step("    失败: %s" % str(e)[:200])
step("DONE")
