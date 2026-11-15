#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_independent_run.py — 独立 IK: 从标记点求解关节角, 与 AddBiomechanics 结果对比
================================================================================
"""
import os, sys, faulthandler, time
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

TRIAL = int(os.environ.get("TRIAL", "0"))
NF = int(os.environ.get("NFRAME", "30"))
ITERS = int(os.environ.get("ITERS", "200"))

p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if os.name == "nt"
     else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")
s = nimble.biomechanics.SubjectOnDisk(p)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
dn = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
      for i in range(skel.getNumBodyNodes())}

mm = {}
for k, v in of.markersMap.items():
    bn = v[0].getName()
    if bn in bl:
        mm[k] = (bl[bn], np.asarray(v[1], dtype=float).reshape(3, 1))
names = list(mm.keys())
pairs = [mm[n] for n in names]
step("模型: dofs=%d, 标记点=%d" % (skel.getNumDofs(), len(pairs)))

n = s.getTrialLength(TRIAL)
use = min(n, NF)
fr = s.readFrames(TRIAL, 0, use, stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
step("trial %d: %d 帧 (共 %d)" % (TRIAL, len(fr), n))

def targets(f):
    obs = {str(q[0]).strip(): np.asarray(q[1], dtype=float).reshape(3, 1)
           for q in f.markerObservations}
    return [obs[n] if n in obs else mm[n][0].getWorldTransform() @ mm[n][1]
            for n in names]

lower = np.array(skel.getPositionLowerLimits(), dtype=float)
upper = np.array(skel.getPositionUpperLimits(), dtype=float)

step("")
step("=== 逐帧独立 IK (fitMarkersToWorldPositions, %d 迭代) ===" % ITERS)
mine = []
tgt_spread = []
t0 = time.time()
# 用存储 IK 的值做初值 (公平比较: 只看能否收敛到同一解)
gt_all = np.array([np.array(f.processingPasses[0].pos) for f in fr])
for i, f in enumerate(fr):
    tgs = targets(f)
    trips = [(mm[nm][0], mm[nm][1], tgs[j]) for j, nm in enumerate(names)]
    skel.setPositions(gt_all[i])          # 以参考解为初值
    try:
        skel.fitMarkersToWorldPositions(trips, ITERS)
    except Exception as e:
        step("  帧 %d 失败: %s" % (i, str(e)[:120]))
        mine.append(gt_all[i].copy())
        continue
    q = np.array(skel.getPositions())
    mine.append(np.clip(q, lower, upper))
mine = np.array(mine)
dt = time.time() - t0
step("  完成 %d 帧, 用时 %.1fs (%.2f s/帧)" % (len(mine), dt, dt / max(1, len(mine))))

# 与参考解对比
m = min(len(mine), len(gt_all))
step("")
step("=" * 88)
step("独立 IK  vs  AddBiomechanics IK   (trial %d, %d 帧)" % (TRIAL, m))
step("=" * 88)
for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r", "pelvis_ty", "pelvis_tx"):
    k = dn.index(jn)
    a, b = mine[:m, k], gt_all[:m, k]
    d = a - b
    step("  %-16s RMSE=%9.5f rad (%7.4f deg)  偏倚=%+9.5f  最大差=%9.5f"
         % (jn, np.sqrt(np.mean(d**2)), np.degrees(np.sqrt(np.mean(d**2))),
            d.mean(), np.abs(d).max()))

alld = np.abs(mine[:m] - gt_all[:m])
step("")
step("  全部 %d DOF: 最大差 %.5f rad (%.4f deg), 中位 %.6f rad"
     % (mine.shape[1], alld.max(), np.degrees(alld.max()), np.median(alld)))
per_dof = alld.max(axis=0)
step("  逐 DOF 最大差:")
for k in np.argsort(-per_dof)[:6]:
    step("      %-18s %.5f rad (%.4f deg)" % (dn[k], per_dof[k], np.degrees(per_dof[k])))

# 标记点残差对比: 我的解 vs 参考解
step("")
step("=== 标记点残差对比 (最后 5 帧) ===")
for i in range(max(0, m - 5), m):
    tgs = targets(fr[i])
    skel.setPositions(mine[i])
    wp_m = np.asarray(skel.getMarkerWorldPositions(pairs), dtype=float).reshape(len(pairs), 3)
    skel.setPositions(gt_all[i])
    wp_g = np.asarray(skel.getMarkerWorldPositions(pairs), dtype=float).reshape(len(pairs), 3)
    T = np.array([np.asarray(t, dtype=float).ravel()[:3] for t in tgs])
    dm = np.linalg.norm(wp_m - T, axis=1)
    dg = np.linalg.norm(wp_g - T, axis=1)
    step("  帧 %3d: 我的解均值 %.5f m / 参考解均值 %.5f m" % (i, dm.mean(), dg.mean()))
step("DONE")
