#!/usr/bin/env bash
# verify_after_numpy_fix.sh — 确认降级 numpy 后环境完好
set -u
PY=/home/liu/venv-b3d/bin/python
echo "=== 关键包版本 ==="
$PY - <<'PYEOF'
import numpy, torch, scipy
print("  numpy  ", numpy.__version__)
print("  torch  ", torch.__version__)
print("  scipy  ", scipy.__version__)
import nimblephysics as nimble
print("  nimblephysics OK")
# 关键功能实测
of = nimble.models.RajagopalHumanBodyModel()
skel = of.skeleton
skel.setPositions(numpy.zeros(skel.getNumDofs()))
bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i) for i in range(skel.getNumBodyNodes())}
mm = {k: (bl[v[0].getName()], numpy.asarray(v[1], dtype=float).reshape(3,1))
      for k, v in of.markersMap.items() if v[0].getName() in bl}
mf = nimble.biomechanics.MarkerFitter(skel, mm)
print("  MarkerFitter 构造 OK, numMarkers =", mf.getNumMarkers())
pairs = list(mm.values())
wp = skel.getMarkerWorldPositions(pairs)
print("  getMarkerWorldPositions OK, len =", len(wp))
PYEOF
echo
echo "=== 现有脚本仍可运行? ==="
cd /mnt/e/muscle/ke9.0/kneeAI-ERAS/experiments
$PY read_b3d_header.py "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d" 2>/dev/null | head -8
