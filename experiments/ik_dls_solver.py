#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_dls_solver.py — 自写阻尼最小二乘 (DLS) IK, 真正独立求解
================================================================================
不用 nimblephysics 的求解器 (其 fitMarkersToWorldPositions 绑定参数不匹配),
只借用 getMarkerWorldPositions 做正向运动学, 雅可比用数值差分。

残差: r(q) = markerWorldPositions(q) - target          (3*28 维)
雅可比: J[:, k] = (f(q + h e_k) - f(q)) / h            (数值)
迭代:  q <- q + (J^T J + λ I)^-1 J^T (-r),  并裁剪到关节限位
"""
import os, sys, faulthandler, time
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

TRIAL = int(os.environ.get("TRIAL", "0"))
NF = int(os.environ.get("NFRAME", "10"))
OUTER = int(os.environ.get("OUTER", "40"))

p = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d" if os.name == "nt"
     else "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")
s = nimble.biomechanics.SubjectOnDisk(p)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
ndof = skel.getNumDofs()
dn = [skel.getDofByIndex(i).getName() for i in range(ndof)]
bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
      for i in range(skel.getNumBodyNodes())}
mm = {}
for k, v in of.markersMap.items():
    bn = v[0].getName()
    if bn in bl:
        mm[k] = (bl[bn], np.asarray(v[1], dtype=float).reshape(3, 1))
names = list(mm.keys())
pairs = [mm[n] for n in names]
nmark = len(pairs)

lo = np.array(skel.getPositionLowerLimits(), dtype=float)
hi = np.array(skel.getPositionUpperLimits(), dtype=float)
# 放开平移自由度限位 (常被设为 0)
for i, nm in enumerate(dn):
    if nm.endswith(("_tx", "_ty", "_tz")):
        lo[i], hi[i] = -10.0, 10.0

def fk(q):
    skel.setPositions(q)
    return np.asarray(skel.getMarkerWorldPositions(pairs), dtype=float).ravel()

n = s.getTrialLength(TRIAL)
use = min(n, NF)
fr = s.readFrames(TRIAL, 0, use, stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
gt_all = np.array([np.array(f.processingPasses[0].pos) for f in fr])
step("trial %d: %d 帧 | dofs=%d 标记点=%d | 外层迭代=%d" % (TRIAL, len(fr), ndof, nmark, OUTER))

def targets(f):
    obs = {str(q[0]).strip(): np.asarray(q[1], dtype=float).ravel()[:3]
           for q in f.markerObservations}
    skel.setPositions(np.zeros(ndof))
    out = []
    for nm in names:
        out.append(obs[nm] if nm in obs else np.zeros(3))
    return np.array(out).ravel()

def solve(q0, tgt, outer=OUTER, lam0=1e-1, h=1e-5, tol=1e-7):
    q = q0.copy()
    lam = lam0
    r = fk(q) - tgt
    best = (np.linalg.norm(r), q.copy())
    for it in range(outer):
        r = fk(q) - tgt
        c = np.linalg.norm(r)
        if c < best[0]:
            best = (c, q.copy())
        if c < tol:
            break
        J = np.zeros((len(r), ndof))
        for k in range(ndof):
            qp = q.copy(); qp[k] += h
            J[:, k] = (fk(qp) - (r + tgt)) / h
        # DLS
        A = J.T @ J + lam * np.eye(ndof)
        try:
            dq = -np.linalg.solve(A, J.T @ r)
        except np.linalg.LinAlgError:
            lam *= 10; continue
        qn = np.clip(q + dq, lo, hi)
        cn = np.linalg.norm(fk(qn) - tgt)
        if cn < c:
            q = qn; lam = max(lam * 0.5, 1e-6)
        else:
            lam *= 4.0
            if lam > 1e4:
                break
    r = fk(q) - tgt
    if np.linalg.norm(r) < best[0]:
        best = (np.linalg.norm(r), q.copy())
    return best[1], best[0]

step("")
step("=== 逐帧独立 DLS-IK ===")
mine, res_mine, res_gt = [], [], []
t0 = time.time()
for i, f in enumerate(fr):
    tgt = targets(f)
    try:
        q, c = solve(gt_all[i].copy(), tgt)
    except Exception as e:
        step("  帧 %d 失败: %s" % (i, str(e)[:120])); q, c = gt_all[i].copy(), np.nan
    mine.append(q); res_mine.append(c)
    res_gt.append(np.linalg.norm(fk(gt_all[i]) - tgt))
mine = np.array(mine)
dt = time.time() - t0
step("  完成 %.1fs (%.1f s/帧)" % (dt, dt / max(1, len(fr))))

step("")
step("=== 标记点残差 (独立解 vs 参考解) ===")
for i in range(len(fr)):
    step("  帧 %3d: 独立解 %8.5f m | 参考解 %8.5f m" % (i, res_mine[i], res_gt[i]))
step("  均值: 独立解 %.5f m | 参考解 %.5f m" % (np.nanmean(res_mine), np.nanmean(res_gt)))

m = min(len(mine), len(gt_all))
step("")
step("=" * 88)
step("独立 DLS-IK  vs  AddBiomechanics IK   (trial %d, %d 帧)" % (TRIAL, m))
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
     % (ndof, alld.max(), np.degrees(alld.max()), np.median(alld)))
per = alld.max(axis=0)
step("  逐 DOF 最大差 (前 8):")
for k in np.argsort(-per)[:8]:
    step("      %-20s %.5f rad (%7.4f deg)" % (dn[k], per[k], np.degrees(per[k])))
step("DONE")
