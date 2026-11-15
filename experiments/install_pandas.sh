#!/bin/bash
set -u
PY=/home/liu/venv-b3d/bin/python
$PY -m pip install -q --upgrade pip 2>&1 | tail -2
$PY -m pip install -q "numpy==1.26.4" "pandas<3" 2>&1 | tail -15
echo "--- versions ---"
$PY -c "import numpy,pandas,sys; print(sys.version.split()[0], 'numpy', numpy.__version__, 'pandas', pandas.__version__)"
echo "--- nimblephysics still ok? ---"
$PY -c "import nimblephysics; print('nimble OK')"
