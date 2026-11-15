#!/usr/bin/env bash
# test_numpy_abi.sh — 验证段错误是否由 numpy 2.x ABI 不兼容引起
set -u
PY=/home/liu/venv-b3d/bin/python

echo "===== 当前版本 ====="
$PY -c "import numpy, torch; print('numpy', numpy.__version__); print('torch', torch.__version__)"

echo
echo "===== 降到 numpy 1.26 (nimblephysics 0.10.52 时代的 ABI) ====="
# 用 --no-deps 避免动 torch
pip install --quiet --no-deps "numpy==1.26.4" > /tmp/np.log 2>&1
echo "rc=$?"
$PY -c "import numpy; print('numpy now', numpy.__version__)" 2>&1 | tail -2

echo
echo "===== 重测标记点 API (空 map 应 OK, 非空 map 是关键) ====="
cat > /tmp/np_test.py <<'PYEOF'
import faulthandler; faulthandler.enable()
import numpy as np, nimblephysics as nimble
print("  numpy", np.__version__, flush=True)
of = nimble.models.RajagopalHumanBodyModel()
skel = of.skeleton
print("  markersMap=%d" % len(of.markersMap), flush=True)
# 空
mf = nimble.biomechanics.MarkerFitter(skel, {})
print("  空 map 构造 OK, numMarkers=%s" % mf.getNumMarkers(), flush=True)
# 非空 (关键)
mm = {k: (v[0], np.asarray(v[1], dtype=float).reshape(3,1)) for k, v in of.markersMap.items()}
print("  >>> 非空 map (%d 项) 构造 ..." % len(mm), flush=True)
mf2 = nimble.biomechanics.MarkerFitter(skel, mm)
print("  *** 成功! numMarkers=%s" % mf2.getNumMarkers(), flush=True)
PYEOF
$PY /tmp/np_test.py 2>&1 | grep -viE 'warning|retriev|assimp' | tail -12
