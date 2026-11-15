#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe3_ik_api.py — 摸清 nimblephysics IK 的可用调用方式
================================================================================
目标: 找到一条可行的"标记点 -> 关节角"路径。
候选:
  A. nimble.biomechanics.StreamingIK
  B. 手工构造 ik 问题 (setPositions + 标记点误差)
  C. nimble.neural.IKMapping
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

print("=" * 94)
print("A. StreamingIK")
print("=" * 94)
SIK = nimble.biomechanics.StreamingIK
print("  静态方法/属性:")
for a in sorted([x for x in dir(SIK) if not x.startswith("_")]):
    try:
        v = getattr(SIK, a)
        doc = (inspect.getdoc(v) or "").split("\n")[0][:80]
        print("    %-34s %s" % (a, doc if doc else type(v).__name__))
    except Exception as e:
        print("    %-34s <%s>" % (a, type(e).__name__))

print()
print("=" * 94)
print("B. 模型加载 (readOpenSimFile)")
print("=" * 94)
for fn in ("readOpenSimFile",):
    try:
        f = getattr(s, fn)
        print("  %s 签名: %s" % (fn, inspect.signature(f) if hasattr(inspect, "signature") else "n/a"))
    except Exception as e:
        print("  %s: %s" % (fn, e))
try:
    f = s.readOpenSimFile
    print("  docstring: %s" % (inspect.getdoc(f) or "")[:300])
except Exception:
    pass

# 尝试实际加载骨架
skel = None
for call_desc, call in (
    ("readOpenSimFile(0)", lambda: s.readOpenSimFile(0)),
    ("readOpenSimFile(0, False)", lambda: s.readOpenSimFile(0, False)),
):
    try:
        skel = call()
        print("  %s -> 成功, 类型 %s" % (call_desc, type(skel).__name__))
        break
    except Exception as e:
        print("  %s -> 失败: %s" % (call_desc, str(e)[:120]))

if skel is not None:
    for a in ("getNumDofs", "getNumBodyNodes", "getNumMarkers", "getMass"):
        try:
            print("    %s() = %s" % (a, getattr(skel, a)()))
        except Exception as e:
            print("    %s() 失败: %s" % (a, str(e)[:80]))
    # 标记点访问
    try:
        b = skel.getBodyNode(0)
        print("    body0 = %s, markers=%d" % (b.getName(), b.getNumMarkers()))
        m = b.getMarker(0) if b.getNumMarkers() else None
        if m:
            print("      marker0 = %s, 局部偏移=%s" % (m.getName(), np.round(m.getLocalPosition(), 4)))
    except Exception as e:
        print("    标记点访问失败: %s" % str(e)[:100])

print()
print("=" * 94)
print("C. nimble.neural.IKMapping")
print("=" * 94)
try:
    IM = nimble.neural.IKMapping
    for a in sorted([x for x in dir(IM) if not x.startswith("_")])[:20]:
        print("    %s" % a)
except Exception as e:
    print("   失败: %s" % e)

print()
print("=" * 94)
print("D. 直接看 Skeleton 是否有标记点求解器")
print("=" * 94)
if skel is not None:
    cand = [a for a in dir(skel) if re.search(r"[Ii][Kk]|Marker|Fit|Solve", a)]
    print("  Skeleton 上相关方法: %s" % cand[:30])
