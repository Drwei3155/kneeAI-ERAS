#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ik_run_real.py — 真跑独立 IK 并与 AddBiomechanics 结果对比
================================================================================
"""
import os, sys, faulthandler, time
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
mf = nimble.biomechanics.MarkerFitter(skel, of.markersMap)
step("MarkerFitter OK, numMarkers=%d, dofs=%d" % (mf.getNumMarkers(), skel.getNumDofs()))

TRIAL, NFRAME = 0, int(os.environ.get("NFRAME", "20"))
n = s.getTrialLength(TRIAL)
use = min(n, NFRAME)
fr = s.readFrames(TRIAL, 0, use, stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
step("trial %d: 读 %d 帧 (共 %d)" % (TRIAL, len(fr), n))

# 组织为 List[Dict[str, (3,1) ndarray]]
obs_list = []
for f in fr:
    d = {}
    for q in f.markerObservations:
        nm = str(q[0]).strip()
        d[nm] = np.asarray(q[1], dtype=float).reshape(3, 1)
    obs_list.append(d)
step("obs_list=%d 帧, 每帧 %d 标记点" % (len(obs_list), len(obs_list[0])))

# 参数
params = nimble.biomechanics.InitialMarkerFitParams()
try:
    params.setMaxTrialsToUseForFitting(1)
except Exception:
    pass
try:
    params.setNumSamplesPerTrial(use)
except Exception:
    pass

step("")
step(">>> runPrescaledPipeline (独立 IK) ...")
t0 = time.time()
try:
    result = mf.runPrescaledPipeline(obs_list, params)
    dt = time.time() - t0
    step("    完成, 用时 %.1fs, 返回类型 %s" % (dt, type(result).__name__))
    step("    结果属性: %s" % [a for a in dir(result) if not a.startswith("_")][:20])
except Exception as e:
    step("    失败: %s" % str(e)[:300])
    sys.exit(1)

# 取 IK 轨迹
pos = None
for attr in ("poseTrajectory", "poses", "positionTrajectory"):
    if hasattr(result, attr):
        v = getattr(result, attr)
        if isinstance(v, list) and v:
            pos = np.array(v, dtype=float)
            step("    用 result.%s: shape=%s" % (attr, pos.shape))
            break
if pos is None:
    step("    未能取得 IK 轨迹, 可用属性如上")
    sys.exit(1)

# 与存储的 KINEMATICS pass 对比
gt = np.array([np.array(f.processingPasses[0].pos) for f in fr])
m = min(len(pos), len(gt))
step("")
step("=" * 80)
step("独立 IK vs AddBiomechanics IK  (trial %d, %d 帧)" % (TRIAL, m))
step("=" * 80)
for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r", "pelvis_ty", "pelvis_tx"):
    k = dn.index(jn)
    a, b = pos[:m, k], gt[:m, k]
    d = a - b
    r = np.corrcoef(a, b)[0, 1] if np.std(a) > 0 and np.std(b) > 0 else float("nan")
    step("  %-16s RMSE=%8.5f rad (%6.3f deg)  偏倚=%+9.5f  最大差=%8.5f  r=%.6f"
         % (jn, np.sqrt(np.mean(d**2)), np.degrees(np.sqrt(np.mean(d**2))),
            d.mean(), np.abs(d).max(), r))

alld = np.abs(pos[:m] - gt[:m])
step("")
step("  全部 %d 个 DOF: 最大差 %.5f rad (%.4f deg), 中位差 %.6f rad"
     % (pos.shape[1], alld.max(), np.degrees(alld.max()), np.median(alld)))
step("DONE")
