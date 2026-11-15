#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_converge_test.py — 独立 DLS-IK 收敛性测试
================================================================================
问题: 40 次外层迭代残差仅从 75mm 降到 65mm。需要知道:
  (1) 是否只是迭代不够 -> 加大迭代看能否趋近 0
  (2) 若收敛到 ~60mm 就停 -> 说明标记点与模型存在固有失配 (软组织伪影/标记点权重)
本脚本逐帧记录残差下降曲线, 并可选择初值。
"""
import os, sys, faulthandler, time
faulthandler.enable()
import numpy as np
import nimblephysics as nimble
def step(m): print(m, flush=True)

TRIAL = int(os.environ.get("TRIAL", "0"))
NF = int(os.environ.get("NFRAME", "3"))
OUTER = int(os.environ.get("OUTER", "300"))
INIT = os.environ.get("INIT", "ref")     # ref | zero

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

lo = np.array(skel.getPositionLowerLimits(), dtype=float)
hi = np.array(skel.getPositionUpperLimits(), dtype=float)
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

def targets(f):
    obs = {str(q[0]).strip(): np.asarray(q[1], dtype=float).ravel()[:3]
           for q in f.markerObservations}
    return np.array([obs[nm] if nm in obs else np.zeros(3) for nm in names]).ravel()

def gd(q0, tgt, outer=OUTER, h=1e-5, lam=1e-2, verbose=False):
    q = q0.copy()
    hist = []
    for it in range(outer):
        r = fk(q) - tgt
        c = np.linalg.norm(r)
        hist.append(c)
        if verbose and (it % 25 == 0 or it == outer - 1):
            step("       iter %3d  |r| = %.5f m" % (it, c))
        J = np.zeros((len(r), ndof))
        base = r + tgt
        for k in range(ndof):
            qp = q.copy(); qp[k] += h
            J[:, k] = (fk(qp) - base) / h
        A = J.T @ J + lam * np.eye(ndof)
        try:
            dq = -np.linalg.solve(A, J.T @ r)
        except np.linalg.LinAlgError:
            break
        # 简单线搜索
        best_q, best_c = q, c
        for alpha in (1.0, 0.5, 0.25, 0.1, 0.05):
            qn = np.clip(q + alpha * dq, lo, hi)
            cn = np.linalg.norm(fk(qn) - tgt)
            if cn < best_c:
                best_q, best_c = qn, cn
                break
        if best_c >= c - 1e-12:
            lam *= 4
            if lam > 1e6:
                break
            continue
        q, lam = best_q, max(lam * 0.7, 1e-8)
    return q, hist

step("=== trial %d, %d 帧, OUTER=%d, INIT=%s ===" % (TRIAL, len(fr), OUTER, INIT))
for i, f in enumerate(fr):
    tgt = targets(f)
    c_ref = np.linalg.norm(fk(gt_all[i]) - tgt)
    step("")
    step("  帧 %d: 参考解 |r| = %.5f m" % (i, c_ref))
    q0 = gt_all[i].copy() if INIT == "ref" else np.zeros(ndof)
    t0 = time.time()
    q, hist = gd(q0, tgt, verbose=True)
    step("     独立解 |r| = %.5f m   (%.1f s, %d 次迭代计入)" % (hist[-1], time.time() - t0, len(hist)))
    step("     残差下降: %.5f -> %.5f  (改善 %.1f%%)"
         % (hist[0], hist[-1], 100 * (hist[0] - hist[-1]) / max(hist[0], 1e-12)))
    d = q - gt_all[i]
    kk = dn.index("knee_angle_r")
    step("     膝角: 独立=%9.5f rad  参考=%9.5f  差=%+9.5f (%.4f deg)"
         % (q[kk], gt_all[i][kk], d[kk], np.degrees(d[kk])))
step("DONE")
