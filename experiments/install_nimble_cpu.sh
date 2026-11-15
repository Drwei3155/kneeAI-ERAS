#!/usr/bin/env bash
# install_nimble_cpu.sh — 用 CPU 版 torch 装 nimblephysics (避免 1.4GB CUDA 依赖)
set -u
VENV="$HOME/venv-b3d"
PY="$VENV/bin/python"
export PATH="$HOME/.local/bin:$PATH"

echo "===== 磁盘空间 ====="
df -h / | tail -1

echo
echo "===== 当前 venv 包状态 ====="
"$PY" -m pip list 2>/dev/null | head -25 || echo "(pip list 失败)"

echo
echo "===== 测试 nimblephysics 是否已可用 ====="
if "$PY" -c "import nimblephysics" 2>/dev/null; then
  echo "nimblephysics 已可用, 跳过安装"
else
  echo "尚未可用, 开始安装 (CPU 版 torch)"
  echo
  echo "--- 步骤1: CPU 版 torch (体积远小于 CUDA 版) ---"
  uv pip install --python "$PY" \
      --index-url https://download.pytorch.org/whl/cpu \
      torch >/tmp/torch.log 2>&1
  echo "torch rc=$? ; $(tail -2 /tmp/torch.log | tr '\n' ' ')"

  echo
  echo "--- 步骤2: nimblephysics (--no-deps 避免拉 CUDA) ---"
  uv pip install --python "$PY" --no-deps nimblephysics==0.10.52 >/tmp/nimble2.log 2>&1
  echo "nimble rc=$? ; $(tail -2 /tmp/nimble2.log | tr '\n' ' ')"

  echo
  echo "--- 步骤3: 补齐 nimblephysics 的少量运行时依赖 ---"
  uv pip install --python "$PY" numpy scipy >/tmp/deps.log 2>&1
  echo "deps rc=$?"
fi

echo
echo "===== 实测: 用 nimblephysics 打开 AB06_split0.b3d ====="
cat > /tmp/t2.py <<'PYEOF'
import nimblephysics as nimble
p = "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d"
s = nimble.biomechanics.SubjectOnDisk(p)
print("  打开成功:", p.split("/")[-1])
try:
    print("  sex=%s  height=%.2f m  mass=%.1f kg" % (
        s.getBiologicalSex(), s.getHeightM(), s.getMassKg()))
except Exception as e:
    print("  元数据读取异常:", e)
print("  trial 数 :", s.getNumTrials())
print("  DOF 数   :", s.getNumDofs())
print("  trial0   :", s.getTrialName(0), "帧数", s.getTrialLength(0))
PYEOF
"$PY" /tmp/t2.py 2>&1 | tail -15

echo
echo "===== 完成; 解释器: $PY ====="
