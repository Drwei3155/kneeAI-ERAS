#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe2_data_sanity.py — 确认标记点与力数据非零 (修正: markerObservations 是成对列表)
"""
import os, re, sys
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

B3D = _p(r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d")
import nimblephysics as nimble

s = nimble.biomechanics.SubjectOnDisk(B3D)
n = s.getTrialLength(0)
print("trial0 帧数 = %d" % n)
fr = s.readFrames(0, 0, n, stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
print("读取 %d 帧" % len(fr))
f0 = fr[0]

print()
print("=" * 92)
print("一、markerObservations 结构")
print("=" * 92)
mo = f0.markerObservations
print("  类型 = %s, 长度 = %d" % (type(mo).__name__, len(mo)))
first = mo[0]
print("  元素类型 = %s, 长度 = %d" % (type(first).__name__, len(first) if hasattr(first, "__len__") else -1))
print("  元素[0] = %r" % (first[0] if hasattr(first, "__getitem__") else first,))
print("  元素[1] = %r" % (first[1] if hasattr(first, "__getitem__") else "",))

names = [str(p[0]) for p in mo]
print("  标记点数 = %d" % len(names))
print("  名称 = %s" % names)

# 组装 (帧, 标记, 3)
M = np.full((len(fr), len(names), 3), np.nan)
for i, f in enumerate(fr):
    for j, pair in enumerate(f.markerObservations):
        v = np.asarray(pair[1], dtype=float).ravel()
        if v.size >= 3:
            M[i, j, :] = v[:3]

print()
print("  NaN 占比 = %.2f%%" % (100.0 * np.isnan(M).mean()))
print("  坐标绝对值最大 = %.4f" % np.nanmax(np.abs(M)))
print("  逐标记有效帧数 (前 30):")
for j in range(min(len(names), 30)):
    ok = np.sum(~np.isnan(M[:, j, 0]))
    rng = (np.nanmax(M[:, j, :]) - np.nanmin(M[:, j, :])) if ok else 0
    print("     %-22s 有效 %3d/%d   活动范围 %.4f" % (names[j], ok, len(fr), rng))

print()
print("=" * 92)
print("二、rawForcePlateForces / CoP")
print("=" * 92)
FP = np.array([list(f.rawForcePlateForces) for f in fr], dtype=float)
CP = np.array([list(f.rawForcePlateCenterOfPressures) for f in fr], dtype=float)
for nm, a in (("forces", FP), ("cop", CP)):
    print("  %-8s shape=%s  NaN占比=%.1f%%  最大绝对值 %.3f"
          % (nm, a.shape, 100 * np.isnan(a).mean() if a.size else 0,
             np.nanmax(np.abs(a)) if a.size and not np.all(np.isnan(a)) else 0))
if FP.size:
    print("  力的逐通道最大值 (前 12): %s" % np.round(np.nanmax(np.abs(FP), axis=0)[:12], 2))

print()
print("=" * 92)
print("三、测力台与地面接触体")
print("=" * 92)
for fn in ("getNumForcePlates", "getGroundForceBodies"):
    try:
        print("  %s = %s" % (fn, getattr(s, fn)()))
    except Exception as e:
        print("  %s 失败: %s" % (fn, e))

print()
print("=" * 92)
print("四、模型中的标记点定义")
print("=" * 92)
txt = s.getOpensimFileText(0)
mk = re.findall(r'<Marker name="([^"]+)"', txt)
print("  <Marker> 数 = %d" % len(mk))
print("  %s" % mk[:40])
bodies = re.findall(r'<Body name="([^"]+)"', txt)
coords = re.findall(r'<Coordinate name="([^"]+)"', txt)
print("  Body 数 = %d : %s" % (len(bodies), bodies))
print("  Coordinate 数 = %d" % len(coords))

print()
print("=" * 92)
print("五、三段 pass 的内容 (确认 pass2 是逆动力学)")
print("=" * 92)
KNEE = coords.index("knee_angle_r") if "knee_angle_r" in coords else None
print("  knee_angle_r 序号 = %s" % KNEE)
for pi in range(s.getTrialNumProcessingPasses(0)):
    t = np.array([list(f.processingPasses[pi].tau) for f in fr], dtype=float)
    p = np.array([list(f.processingPasses[pi].pos) for f in fr], dtype=float)
    g = np.array([list(f.processingPasses[pi].groundContactForce) for f in fr], dtype=float)
    names_pass = ["KINEMATICS", "LOW_PASS", "DYNAMICS"]
    tag = names_pass[pi] if pi < 3 else "pass%d" % pi
    print("  pass%d (%-11s) |tau|max=%9.3f  knee pos=[%7.3f,%7.3f] rad  |GCF|max=%8.2f"
          % (pi, tag, np.max(np.abs(t)) if t.size else 0,
             np.min(p[:, KNEE]) if KNEE is not None else 0,
             np.max(p[:, KNEE]) if KNEE is not None else 0,
             np.max(np.abs(g)) if g.size else 0))
