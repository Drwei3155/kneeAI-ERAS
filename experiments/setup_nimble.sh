#!/usr/bin/env bash
# setup_nimble.sh — 在 WSL 内装 Python 3.11 + nimblephysics，使 b3d 可完整解析
set -u
echo "===== 1. 安装 uv (用于获取 Python 3.11) ====="
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh >/tmp/uv.log 2>&1
  export PATH="$HOME/.local/bin:$PATH"
fi
command -v uv && uv --version || { echo "uv 安装失败"; tail -20 /tmp/uv.log; exit 1; }

echo
echo "===== 2. 安装 Python 3.11 ====="
uv python install 3.11 >/tmp/py.log 2>&1 && echo "Python 3.11 就绪" || { echo "失败"; tail -20 /tmp/py.log; exit 1; }

echo
echo "===== 3. 建立 venv 并安装 nimblephysics ====="
cd "$HOME" || exit 1
uv venv --python 3.11 "$HOME/venv-b3d" >/tmp/venv.log 2>&1 && echo "venv 建立: $HOME/venv-b3d" || { echo "venv 失败"; tail -20 /tmp/venv.log; exit 1; }
"$HOME/venv-b3d/bin/python" -m ensurepip --upgrade >/dev/null 2>&1 || true
uv pip install --python "$HOME/venv-b3d/bin/python" nimblephysics==0.10.52 >/tmp/nimble.log 2>&1
rc=$?
if [ $rc -ne 0 ]; then
  echo "nimblephysics 安装失败 (rc=$rc):"; tail -25 /tmp/nimble.log; exit 1
fi
echo "nimblephysics 安装成功"

echo
echo "===== 4. 实测能否用 nimblephysics 打开 b3d ====="
cat > /tmp/t.py <<'PYEOF'
import nimblephysics as nimble
p = "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d"
s = nimble.biomechanics.SubjectOnDisk(p)
print("  打开成功:", p.split("/")[-1])
print("  受试者: sex=%s  height=%.2f m  mass=%.1f kg" % (
    s.getBiologicalSex(), s.getHeightM(), s.getMassKg()))
print("  trial 数:", s.getNumTrials())
print("  DOF 数 :", s.getNumDofs())
print("  trial0 名称:", s.getTrialName(0))
print("  trial0 帧数:", s.getTrialLength(0))
PYEOF
"$HOME/venv-b3d/bin/python" /tmp/t.py 2>&1 | tail -20

echo
echo "===== 完成 ====="
echo "解释器: $HOME/venv-b3d/bin/python"
