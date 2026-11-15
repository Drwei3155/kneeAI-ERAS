#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe4_ik_setup.py — 摸清 OpenSimFile 与 Skeleton 的标记点接口, 并尝试跑通一次 IK
================================================================================
关键: readOpenSimFile(0, '', True) 跳过几何加载以避免刷屏警告。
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

# 静默加载: ignoreGeometry=True
osim = s.readOpenSimFile(0, "", True)
print("=" * 94)
print("一、OpenSimFile 内容")
print("=" * 94)
attrs = [a for a in dir(osim) if not a.startswith("_")]
print("  属性/方法: %s" % attrs)
for a in attrs:
    try:
        v = getattr(osim, a)
        if callable(v):
            continue
        if isinstance(v, (list, tuple)):
            print("    %-26s list len=%d" % (a, len(v)))
        elif isinstance(v, (int, float, bool, str)):
            print("    %-26s %r" % (a, v))
        else:
            print("    %-26s %s" % (a, type(v).__name__))
    except Exception as e:
        print("    %-26s <%s>" % (a, type(e).__name__))

skel = getattr(osim, "skeleton", None)
if skel is None:
    # 尝试其他常见字段名
    for cand in ("skel", "skeleton", "model"):
        skel = getattr(osim, cand, None)
        if skel is not None:
            print("  -> skeleton 字段名 = %s" % cand)
            break

print()
print("=" * 94)
print("二、Skeleton 标记点接口")
print("=" * 94)
if skel is not None:
    print("  getNumDofs()      = %s" % skel.getNumDofs())
    print("  getNumBodyNodes() = %s" % skel.getNumBodyNodes())
    print("  getMass()         = %.3f" % skel.getMass())
    for a in ("trackingMarkers", "anatomicalMarkers"):
        try:
            v = getattr(skel, a)
            if callable(v):
                r = v()
                print("  %s() -> %s len=%s" % (a, type(r).__name__, len(r) if hasattr(r, "__len__") else "-"))
            else:
                print("  %s -> %s len=%s" % (a, type(v).__name__, len(v) if hasattr(v, "__len__") else "-"))
        except Exception as e:
            print("  %s 失败: %s" % (a, str(e)[:110]))

    # 逐体检查标记点
    print()
    print("  逐体 (body) 的标记点:")
    total = 0
    for bi in range(skel.getNumBodyNodes()):
        b = skel.getBodyNode(bi)
        try:
            nm = b.getNumMarkers()
        except Exception:
            nm = -1
        if nm and nm > 0:
            names = []
            for mi in range(nm):
                try:
                    names.append(b.getMarker(mi).getName())
                except Exception:
                    names.append("?")
            print("    %-12s %d 个: %s" % (b.getName(), nm, names))
            total += nm
    print("  标记点合计 = %d" % total)
    print()
    print("  Skeleton 上与 IK/标记 相关的方法:")
    print("    %s" % [x for x in dir(skel) if re.search(r"[Mm]arker|[Ii][Kk]|Positions|setPositions", x)][:25])
else:
    print("  未能取得 skeleton")

print()
print("=" * 94)
print("三、DOF 名称 (与坐标对应)")
print("=" * 94)
if skel is not None:
    try:
        names = [skel.getDofByIndex(i).getName() for i in range(skel.getNumDofs())]
        print("  %d 个 DOF: %s" % (len(names), names))
    except Exception as e:
        print("  取 DOF 名失败: %s" % str(e)[:110])
