#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe5_ik_call.py — 摸清 fitMarkersToWorldPositions 的签名并尝试单帧 IK
================================================================================
"""
import os, re, sys, inspect
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

B3D = _p(r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d")
import nimblephysics as nimble

s = nimble.biomechanics.SubjectOnDisk(B3D)
osim = s.readOpenSimFile(0, "", True)
skel = osim.skeleton

print("=" * 94)
print("一、标记点映射与数量")
print("=" * 94)
print("  markersMap: dict, %d 项" % len(osim.markersMap))
for k, v in list(osim.markersMap.items())[:6]:
    print("     %-22s -> %s" % (k, type(v).__name__))
print("  anatomicalMarkers: %d 项, 例: %s" % (len(osim.anatomicalMarkers),
      [str(x)[:40] for x in osim.anatomicalMarkers[:3]]))
print("  trackingMarkers : %d 项, 例: %s" % (len(osim.trackingMarkers),
      [str(x)[:40] for x in osim.trackingMarkers[:3]]))
print("  skeleton.getNumMarkers() = %s" % skel.getNumMarkers())
print("  warnings: %s" % [str(w)[:90] for w in osim.warnings])

print()
print("=" * 94)
print("二、关键方法签名 (docstring 首行)")
print("=" * 94)
for a in ("fitMarkersToWorldPositions", "getMarkerWorldPositions", "getNumMarkers",
          "getMarkerMapWorldPositions", "convertMarkerMap", "setPositions",
          "getPositions", "clampPositionsToLimits", "fitJointsToWorldPositions"):
    try:
        f = getattr(skel, a)
        doc = (inspect.getdoc(f) or "").split("\n")[0]
        print("  %-30s %s" % (a, doc[:150] if doc else "<无 docstring>"))
    except Exception as e:
        print("  %-30s <%s>" % (a, type(e).__name__))

print()
print("=" * 94)
print("三、尝试单帧 IK")
print("=" * 94)
fr = s.readFrames(0, 0, 2, stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
mo = fr[0].markerObservations
obs = {str(p[0]).strip(): np.asarray(p[1], dtype=float).ravel()[:3] for p in mo}
print("  观测标记点数 = %d" % len(obs))
common = [k for k in obs if k in osim.markersMap]
print("  与模型 markersMap 交集 = %d : %s" % (len(common), common[:10]))
missing = [k for k in obs if k not in osim.markersMap]
print("  观测有但模型无 = %s" % missing)

# 用 markersMap 构造 body -> local offset 映射
body2marks = {}
for mname, val in osim.markersMap.items():
    try:
        body = val[0]
        off = np.asarray(val[1], dtype=float).ravel()[:3]
        body2marks.setdefault(body.getName(), []).append((mname, off))
    except Exception:
        pass
print("  模型 markersMap 覆盖身体数 = %d" % len(body2marks))
tot = sum(len(v) for v in body2marks.values())
print("  模型标记点总数 = %d" % tot)

# 打印几个示例
n = 0
for b, lst in body2marks.items():
    for mname, off in lst:
        if n < 6:
            print("     %-12s %-22s offset=%s" % (b, mname, np.round(off, 4)))
        n += 1

# 尝试调用: 先试 markersMap 形式
print()
print("  --- 尝试 fitMarkersToWorldPositions(obs_dict, maxIters) ---")
try:
    r = skel.fitMarkersToWorldPositions(obs, 50)
    print("     返回类型 %s" % type(r).__name__)
    if isinstance(r, (list, tuple, np.ndarray)):
        arr = np.asarray(r, dtype=float)
        print("     len=%s" % (len(arr),))
except Exception as e:
    print("     失败: %s" % str(e)[:200])
