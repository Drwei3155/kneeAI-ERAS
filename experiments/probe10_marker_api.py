#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe10_marker_api.py — 探明 Marker 类与 StreamingIK 的可构造性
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
def step(m): print("%s" % m, flush=True)

step("=== nimble 顶层中与 Marker 相关的类 ===")
top = [x for x in dir(nimble) if "arker" in x]
step("  %s" % top)
for mod in ("dynamics", "biomechanics", "neural"):
    m = getattr(nimble, mod, None)
    if m:
        c = [x for x in dir(m) if "arker" in x]
        step("  nimble.%s: %s" % (mod, c))

step("")
step("=== Marker 构造函数签名 ===")
MK = getattr(nimble, "Marker", None) or getattr(getattr(nimble, "dynamics", None), "Marker", None)
if MK is not None:
    doc = inspect.getdoc(MK) or ""
    step("  Marker doc 首 3 行: %s" % " | ".join(doc.split("\n")[:3]))
    for a in sorted([x for x in dir(MK) if not x.startswith("_")])[:20]:
        step("     %s" % a)
else:
    step("  未找到 Marker 类")

step("")
step("=== 试着构造 Marker ===")
s = nimble.biomechanics.SubjectOnDisk(B3D)
skel = s.readSkel(0)
of = s.readOpenSimFile(0, "", True)
# 取 markersMap 里的一个 body 名, 再从 skel 里找同名 body
mkname = list(of.markersMap.keys())[0]
body0, off0 = of.markersMap[mkname]
step("  markersMap['%s']: body.getName()=%s off=%s" % (mkname, body0.getName(), np.round(np.asarray(off0).ravel()[:3],4)))

# 从 skel 里找同名 body
target = None
for i in range(skel.getNumBodyNodes()):
    b = skel.getBodyNode(i)
    if b.getName() == body0.getName():
        target = b
        break
step("  skel 中找到同名 body: %s" % (target.getName() if target else "未找到"))

if MK is not None and target is not None:
    for desc, args in (
        ("Marker(name, body, offset)", (mkname, target, np.asarray(off0, dtype=float).ravel()[:3])),
        ("Marker(body, offset, name)", (target, np.asarray(off0, dtype=float).ravel()[:3], mkname)),
    ):
        try:
            m = MK(*args)
            step("  %s -> 成功, name=%s local=%s" % (desc, m.getName(), np.round(m.getLocalPosition(), 4)))
            break
        except Exception as e:
            step("  %s -> 失败: %s" % (desc, str(e)[:150]))

step("")
step("=== StreamingIK 构造 ===")
SIK = nimble.biomechanics.StreamingIK
doc = inspect.getdoc(SIK) or ""
step("  doc: %s" % " | ".join(doc.split("\n")[:4]))
for a in ("estimateState", "observeMarkers", "reset", "setAnthropometricPrior"):
    f = getattr(SIK, a, None)
    if f:
        d = (inspect.getdoc(f) or "").split("\n")[0]
        step("  %-24s %s" % (a, d[:150]))
