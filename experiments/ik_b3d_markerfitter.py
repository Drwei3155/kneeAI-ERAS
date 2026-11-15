#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_b3d_markerfitter.py — 用 MarkerFitter 跑 b3d 的独立 IK (numpy 1.26 修复后)
================================================================================
数据链: 观测标记点(28) + b3d 缩放模型 + markersMap -> MarkerFitter -> IK 关节角
对比:   b3d processingPasses[0].pos (AddBiomechanics 的 IK 结果)
"""
import os, sys, faulthandler, time
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

step("numpy %s / torch import test" % np.__version__)
try:
    import torch
    step("  torch %s OK (numpy 1.26 兼容)" % torch.__version__)
except Exception as e:
    step("  torch 导入失败: %s" % str(e)[:150])

p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if os.name == "nt"
     else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")

s = nimble.biomechanics.SubjectOnDisk(p)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
dn = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
step("b3d 模型: dofs=%d bodies=%d markersMap=%d"
     % (skel.getNumDofs(), skel.getNumBodyNodes(), len(of.markersMap)))

# 实测: markersMap 的 body 指针在本 numpy 下是否有效
step("")
step("=== 先验证 markersMap 的 body 指针是否可用 ===")
try:
    k0 = list(of.markersMap.keys())[0]
    b0 = of.markersMap[k0][0]
    step("  %s -> body '%s', scale=%s" % (k0, b0.getName(), np.round(b0.getScale(), 4)))
except Exception as e:
    step("  失败: %s" % str(e)[:150])

# 构造 MarkerFitter: 先试原生 markersMap
step("")
step("=== 构造 MarkerFitter ===")
mf = None
for desc, args in (
    ("MarkerFitter(skel, of.markersMap)", (skel, of.markersMap)),
):
    try:
        mf = nimble.biomechanics.MarkerFitter(*args)
        step("  %s -> OK, numMarkers=%d" % (desc, mf.getNumMarkers()))
        break
    except Exception as e:
        step("  %s -> 失败: %s" % (desc, str(e)[:180]))

if mf is None:
    # 用骨架自身 body 重建
    bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
          for i in range(skel.getNumBodyNodes())}
    mm = {}
    for k, v in of.markersMap.items():
        bn = v[0].getName()
        if bn in bl:
            mm[k] = (bl[bn], np.asarray(v[1], dtype=float).reshape(3, 1))
    mf = nimble.biomechanics.MarkerFitter(skel, mm)
    step("  重建 map (%d 项) -> OK, numMarkers=%d" % (len(mm), mf.getNumMarkers()))

step("")
step("=== 读取标记点观测 ===")
n = s.getTrialLength(0)
fr = s.readFrames(0, 0, n, stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
names = [str(q[0]).strip() for q in fr[0].markerObservations]
M = np.full((len(fr), len(names), 3), np.nan)
for i, f in enumerate(fr):
    for j, q in enumerate(f.markerObservations):
        v = np.asarray(q[1], dtype=float).ravel()
        if v.size >= 3:
            M[i, j, :] = v[:3]
step("  观测: %d 帧 × %d 标记点, NaN=%.2f%%" % (M.shape[0], M.shape[1],
                                              100 * np.isnan(M).mean()))

# 标记点顺序: MarkerFitter 内部顺序未知, 需按名字对齐
mf_names = None
try:
    # 尝试取内部标记点名单
    for a in ("getMarkerNames", "getMarkers", "getMarkerOrder"):
        if hasattr(mf, a):
            mf_names = getattr(mf, a)()
            step("  通过 %s 取得名单 (%s 项)" % (a, len(mf_names)))
            break
except Exception as e:
    step("  取名单失败: %s" % str(e)[:120])

step("")
step("=== 用真实标记点轨迹跑 IK ===")
step("  可用方法: %s" % [x for x in dir(mf) if "Pipeline" in x or "Marker" in x][:14])

# runPrescaledPipeline 是 AddBiomechanics 用的入口
for meth in ("runPrescaledPipeline", "runKinematicsPipeline"):
    if not hasattr(mf, meth):
        continue
    f = getattr(mf, meth)
    step("")
    step(">>> 尝试 %s" % meth)
    try:
        import inspect
        doc = (inspect.getdoc(f) or "").split("\n")[0]
        step("    签名提示: %s" % doc[:220])
    except Exception:
        pass
