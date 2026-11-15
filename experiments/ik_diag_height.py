#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_diag_height.py — 诊断 getHeight 为 0 的原因并尝试绕过
================================================================================
"""
import os, sys, faulthandler
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if os.name == "nt"
     else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")
s = nimble.biomechanics.SubjectOnDisk(p)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
dn = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
step("dofs=%d bodies=%d" % (skel.getNumDofs(), skel.getNumBodyNodes()))
step("bodies: %s" % [skel.getBodyNode(i).getName() for i in range(skel.getNumBodyNodes())])

# 1. 零位姿下的高度
skel.setPositions(np.zeros(skel.getNumDofs()))
try:
    step("getHeight(zeros) = %s" % skel.getHeight(skel.getPositions()))
except Exception as e:
    step("getHeight(zeros) 失败: %s" % str(e)[:150])

# 2. 用存储 IK 位姿下的高度
fr = s.readFrames(0, 0, 5, stride=1, includeSensorData=True, includeProcessingPasses=True)
gt = np.array(fr[0].processingPasses[0].pos)
skel.setPositions(gt)
try:
    step("getHeight(stored IK) = %s" % skel.getHeight(skel.getPositions()))
except Exception as e:
    step("getHeight(stored) 失败: %s" % str(e)[:150])

# 3. 骨架是否有 getHeight 所需的一切
step("")
step("getHeight 相关方法: %s" % [x for x in dir(skel) if "Height" in x or "height" in x])
for a in ("getBodyNodes", "getRootBodyNode"):
    try:
        v = getattr(skel, a)
        r = v() if callable(v) else v
        step("  %s -> %s" % (a, type(r).__name__))
    except Exception as e:
        step("  %s 失败: %s" % (a, str(e)[:100]))

# 4. MTP 关节是否真缺
step("")
step("模型中 MTP 相关: %s" % [d for d in dn if "mtp" in d.lower()])
step("模型 body 中 foot/toe: %s" % [skel.getBodyNode(i).getName()
      for i in range(skel.getNumBodyNodes()) if "toe" in skel.getBodyNode(i).getName().lower()])

# 5. MarkerFitter 的 checkForEnoughMarkers
step("")
mf = nimble.biomechanics.MarkerFitter(skel, of.markersMap)
step("MarkerFitter numMarkers=%d" % mf.getNumMarkers())
try:
    step("checkForEnoughMarkers() = %s" % mf.checkForEnoughMarkers())
except Exception as e:
    step("checkForEnoughMarkers 失败: %s" % str(e)[:150])

# 6. 试 runKinematicsPipeline (可能需要 newClip)
step("")
n = s.getTrialLength(0)
use = min(n, 20)
fr2 = s.readFrames(0, 0, use, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs_list = []
for f in fr2:
    obs_list.append({str(q[0]).strip(): np.asarray(q[1], dtype=float).reshape(3, 1)
                     for q in f.markerObservations})
params = nimble.biomechanics.InitialMarkerFitParams()
newClip = [True] + [False] * (len(obs_list) - 1)
for meth, args in (("runKinematicsPipeline", (obs_list, newClip, params)),
                   ("runMultiTrialKinematicsPipeline", ([obs_list], [newClip], params))):
    if not hasattr(mf, meth):
        continue
    step(">>> %s ..." % meth)
    try:
        t0 = __import__("time").time()
        r = getattr(mf, meth)(*args)
        step("    完成 %.1fs, 类型 %s" % (__import__("time").time() - t0, type(r).__name__))
        attrs = [a for a in dir(r) if not a.startswith("_")]
        step("    属性: %s" % attrs[:16])
        for attr in attrs:
            try:
                v = getattr(r, attr)
                if isinstance(v, list) and v and isinstance(v[0], (list, np.ndarray)):
                    arr = np.array(v, dtype=float)
                    step("    -> %s shape=%s" % (attr, arr.shape))
            except Exception:
                pass
        # 与存储 IK 比较
        for attr in ("poseTrajectory", "poses"):
            if hasattr(r, attr):
                pos = np.array(getattr(r, attr), dtype=float)
                m = min(len(pos), len(gt) if False else 0)
                break
        break
    except Exception as e:
        step("    失败: %s" % str(e)[:250])
step("DONE")
