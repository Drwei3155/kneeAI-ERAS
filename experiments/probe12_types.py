#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe12_types.py — 最后一搏: 参数类型/格式变体
================================================================================
候选差异:
  V1 offset/target 用原生 list 而非 numpy
  V2 三元组顺序 (body, offset, target) vs (body, target, offset)
  V3 只传 (body, offset) 二元组
每个变体独立进程运行, 避免一次段错误带走全部结果。
"""
import os, re, sys, faulthandler
faulthandler.enable()
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

VARIANT = sys.argv[1] if len(sys.argv) > 1 else "V1"
B3D = _p(r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d")
import nimblephysics as nimble
print("VARIANT=%s" % VARIANT, flush=True)

s = nimble.biomechanics.SubjectOnDisk(B3D)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton                # 持有引用
dn = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i) for i in range(skel.getNumBodyNodes())}

fr = s.readFrames(0, 0, 2, stride=1, includeSensorData=True, includeProcessingPasses=True)
obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3]
       for p in fr[0].markerObservations}
gt = np.array(fr[0].processingPasses[0].pos)

items = []
for mn, val in of.markersMap.items():
    if mn not in obs:
        continue
    items.append((bl[val[0].getName()],
                  np.asarray(val[1], dtype=float).ravel()[:3],
                  obs[mn]))
print("items=%d" % len(items), flush=True)

if VARIANT == "V1":       # 原生 list
    mk = [(b, list(map(float, o)), list(map(float, t))) for b, o, t in items]
elif VARIANT == "V2":     # (body, target, offset)
    mk = [(b, list(map(float, t)), list(map(float, o))) for b, o, t in items]
elif VARIANT == "V3":     # 二元组
    mk = [(b, list(map(float, o))) for b, o, t in items]
elif VARIANT == "V4":     # numpy 但 offset 为 (3,1)
    mk = [(b, np.asarray(o).reshape(3, 1), np.asarray(t).reshape(3, 1)) for b, o, t in items]
else:
    mk = items

skel.setPositions(np.zeros(skel.getNumDofs()))
print("calling getMarkerWorldPositions ...", flush=True)
try:
    wp = skel.getMarkerWorldPositions(mk)
    arr = np.asarray(wp, dtype=float)
    print("  OK shape=%s" % (arr.shape,), flush=True)
    print("  首3=%s" % np.round(arr.ravel()[:3], 4), flush=True)
except Exception as e:
    print("  失败: %s" % str(e)[:200], flush=True)
    sys.exit(0)

print("calling fitMarkersToWorldPositions(mk, 20) ...", flush=True)
try:
    skel.setPositions(np.zeros(skel.getNumDofs()))
    skel.fitMarkersToWorldPositions(mk, 20)
    p = skel.getPositions()
    err = np.abs(p - gt)
    print("  OK 与存储IK 最大差=%.5f rad (%.3f deg) 中位=%.5f"
          % (err.max(), np.degrees(err.max()), np.median(err)), flush=True)
    for jn in ("knee_angle_r", "hip_flexion_r", "ankle_angle_r"):
        k = dn.index(jn)
        print("     %-16s mine=%9.5f stored=%9.5f diff=%8.5f" % (jn, p[k], gt[k], p[k]-gt[k]), flush=True)
except Exception as e:
    print("  失败: %s" % str(e)[:200], flush=True)
print("DONE", flush=True)
