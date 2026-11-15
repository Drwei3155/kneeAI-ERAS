#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe_recompute_feasibility.py — 探明独立 IK/ID 重算所需的数据与 API
================================================================================
需要确认:
  (1) SubjectOnDisk 是否提供模型 (readOpenSimFile / getOpensimFileText)
  (2) sensor frame 是否有 markerObservations (原始标记点)
  (3) 是否有原始测力台力 (rawForcePlateForces / groundContactForce)
  (4) processingPasses 各 pass 的类型与内容
  (5) 各处理阶段的时序/时间戳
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

print("=" * 96)
print("一、SubjectOnDisk 可用方法 (与模型/标记点/力相关)")
print("=" * 96)
meth = [m for m in dir(s) if not m.startswith("_")]
key = [m for m in meth if re.search(r"OpenSim|Model|Marker|Force|Plate|Frame|Trial|Pass|Dof|Mass|Height|Sex|Acc|Gyro|Custom", m)]
for m in sorted(key):
    print("   %s" % m)

print()
print("=" * 96)
print("二、模型是否可取")
print("=" * 96)
try:
    txt = s.getOpensimFileText(0)
    print("   getOpensimFileText(0): %s" % ("可取, %d 字符" % len(txt) if txt else "空"))
    if txt:
        # 找关节与坐标名
        joints = re.findall(r'<Joint name="([^"]+)"', txt)
        coords = re.findall(r'<Coordinate name="([^"]+)"', txt)
        bodies = re.findall(r'<Body name="([^"]+)"', txt)
        print("     Joint 数 %d: %s" % (len(joints), joints[:8]))
        print("     Coordinate 数 %d: %s" % (len(coords), coords[:8]))
        print("     Body 数 %d: %s" % (len(bodies), bodies[:6]))
except Exception as e:
    print("   getOpensimFileText 失败: %s" % e)

print()
print("=" * 96)
print("三、标记点 / 力 数据 (sensor frame)")
print("=" * 96)
n = s.getTrialLength(0)
fr = s.readFrames(0, 0, min(n, 3), stride=1,
                  includeSensorData=True, includeProcessingPasses=True)
f0 = fr[0]
print("   帧对象属性:")
for a in sorted([x for x in dir(f0) if not x.startswith("_")]):
    try:
        v = getattr(f0, a)
        if callable(v):
            continue
        if isinstance(v, (list, tuple)):
            desc = "len=%d" % len(v)
            if v and isinstance(v[0], (int, float)):
                desc += " 前3=%s" % [round(float(x), 3) for x in v[:3]]
        elif isinstance(v, (int, float, bool, str)):
            desc = repr(v)[:70]
        else:
            desc = type(v).__name__
        print("     %-32s %s" % (a, desc))
    except Exception as e:
        print("     %-32s <读取异常 %s>" % (a, type(e).__name__))

print()
print("=" * 96)
print("四、processingPasses 结构与类型")
print("=" * 96)
npasses = s.getTrialNumProcessingPasses(0)
print("   trial0 pass 数: %d" % npasses)
for pi, p in enumerate(f0.processingPasses):
    print("   pass %d:" % pi)
    for a in ("type", "pos", "vel", "acc", "tau",
              "groundContactForce", "groundContactWrench",
              "groundContactCenterOfPressure", "groundContactTorque"):
        try:
            v = getattr(p, a)
            if isinstance(v, (list, tuple, np.ndarray)):
                arr = np.asarray(v, dtype=float)
                print("     %-32s shape=%s  前3=%s" % (
                    a, arr.shape, np.round(arr.ravel()[:3], 4) if arr.size else "[]"))
            else:
                print("     %-32s %r" % (a, v))
        except Exception as e:
            print("     %-32s <%s>" % (a, type(e).__name__))

print()
print("=" * 96)
print("五、PassType 枚举")
print("=" * 96)
try:
    PT = nimble.biomechanics.ProcessingPassType
    for name in dir(PT):
        if not name.startswith("_"):
            print("   %s = %s" % (name, getattr(PT, name)))
except Exception as e:
    print("   取枚举失败: %s" % e)

print()
print("=" * 96)
print("六、是否有逆动力学求解器")
print("=" * 96)
for mod in ("biomechanics", "dynamics", "neural"):
    try:
        m = getattr(nimble, mod, None)
        if m is None:
            continue
        cand = [x for x in dir(m) if re.search(r"Inverse|ID|Dynamics|Fitter|IK|Solver", x)]
        if cand:
            print("   nimble.%s: %s" % (mod, cand[:14]))
    except Exception:
        pass
