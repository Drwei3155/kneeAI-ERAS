#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe13_streaming_ik.py — 最后一搏之二: StreamingIK (绕开骨架标记点方法)
================================================================================
StreamingIK:
   observeMarkers(markers: List[Vector3], classes: List[int], timestamp: float)
   estimateState(now: int, numHistory=20, polynomialDegree=3)
   setAnthropometricPrior(prior)
需要 IKMapping 提供哪些关节参与求解。
"""
import os, re, sys, faulthandler, inspect
faulthandler.enable()
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

B3D = _p(r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d")
import nimblephysics as nimble
def step(m): print(m, flush=True)

step("=== StreamingIK.observeMarkers 完整签名 ===")
d = inspect.getdoc(nimble.biomechanics.StreamingIK.observeMarkers) or ""
step("  %s" % " | ".join(d.split("\n")[:3]))

step("")
step("=== IKMapping 构造与维度 ===")
IM = nimble.neural.IKMapping
step("  IKMapping 构造器 doc: %s" % ((inspect.getdoc(IM) or "").split("\n")[0][:160]))

s = nimble.biomechanics.SubjectOnDisk(B3D)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
ndof = skel.getNumDofs()
step("  skel dofs=%d" % ndof)

# 尝试构造 IKMapping: 全 1 (所有 DOF 参与)
for desc, args in (("IKMapping()", ()), ("IKMapping(ndof)", (ndof,))):
    try:
        im = IM(*args)
        step("  %s -> ok, getPosDim=%s getVelDim=%s" % (desc, im.getPosDim(), im.getVelDim()))
        break
    except Exception as e:
        step("  %s -> 失败: %s" % (desc, str(e)[:140]))

step("")
step("=== 尝试构造 StreamingIK ===")
SIK = nimble.biomechanics.StreamingIK
sik = None
for desc, args in (
    ("StreamingIK(skel, im)", (skel, im)),
    ("StreamingIK(skel, ndof)", (skel, ndof)),
    ("StreamingIK(skel)", (skel,)),
):
    try:
        sik = SIK(*args)
        step("  %s -> ok" % desc)
        break
    except Exception as e:
        step("  %s -> 失败: %s" % (desc, str(e)[:160]))

if sik is None:
    step("StreamingIK 构造失败, 终止")
    sys.exit(0)

step("")
step("=== 丢入标记点并求解 ===")
fr = s.readFrames(0, 0, 2, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs = [np.asarray(p[1], dtype=float).ravel()[:3] for p in fr[0].markerObservations]
names = [str(p[0]).strip() for p in fr[0].markerObservations]
step("  标记点 %d 个" % len(obs))

# classes 参数含义未知, 先试全 0
for cls_desc, classes in (("全 0", [0]*len(obs)), ("全 1", [1]*len(obs))):
    try:
        sik.observeMarkers(obs, classes, 0.0)
        step("  observeMarkers(%s) -> ok" % cls_desc)
        break
    except Exception as e:
        step("  observeMarkers(%s) -> 失败: %s" % (cls_desc, str(e)[:160]))

try:
    sik.estimateState(0, 20, 3)
    step("  estimateState -> ok")
    p = skel.getPositions()
    gt = np.array(fr[0].processingPasses[0].pos)
    dn = [skel.getDofByIndex(i).getName() for i in range(ndof)]
    err = np.abs(p - gt)
    step("  与存储IK 最大差=%.5f rad (%.3f deg) 中位=%.5f"
         % (err.max(), np.degrees(err.max()), np.median(err)))
    for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r"):
        k = dn.index(jn)
        step("     %-16s mine=%9.5f stored=%9.5f diff=%8.5f" % (jn, p[k], gt[k], p[k]-gt[k]))
except Exception as e:
    step("  estimateState -> 失败: %s" % str(e)[:200])

step("DONE")
