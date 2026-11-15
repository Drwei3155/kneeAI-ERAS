#!/usr/bin/env bash
# test_numpy_abi2.sh — 强制降级 numpy 并重测
set -u
PY=/home/liu/venv-b3d/bin/python

echo "===== 上次失败原因 ====="
tail -12 /tmp/np.log 2>/dev/null || echo "(无日志)"

echo
echo "===== 强制安装 numpy 1.26.4 ====="
$PY -m pip install --force-reinstall --no-deps --no-cache-dir \
    -i https://pypi.tuna.tsinghua.edu.cn/simple \
    "numpy==1.26.4" 2>&1 | tail -6
echo "--- 实际版本 ---"
$PY -c "import numpy; print(numpy.__version__)" 2>&1 | tail -2

echo
echo "===== 重测标记点 API ====="
cat > /tmp/np_test2.py <<'PYEOF'
import faulthandler; faulthandler.enable()
import numpy as np, nimblephysics as nimble
print("  numpy", np.__version__, flush=True)
of = nimble.models.RajagopalHumanBodyModel()
skel = of.skeleton
print("  markersMap=%d" % len(of.markersMap), flush=True)
mf = nimble.biomechanics.MarkerFitter(skel, {})
print("  空 map OK, numMarkers=%s" % mf.getNumMarkers(), flush=True)
mm = {k: (v[0], np.asarray(v[1], dtype=float).reshape(3,1)) for k, v in of.markersMap.items()}
print("  >>> 非空 map (%d 项) 构造 ..." % len(mm), flush=True)
mf2 = nimble.biomechanics.MarkerFitter(skel, mm)
print("  *** 成功! numMarkers=%s" % mf2.getNumMarkers(), flush=True)
print("  *** getMarkerIsTracking 示例:", mf2.getMarkerIsTracking(), flush=True)
PYEOF
$PY /tmp/np_test2.py 2>&1 | grep -viE 'warning|retriev|assimp' | tail -12
