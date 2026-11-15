#!/usr/bin/env bash
# nimble_via_mirror.sh — 经国内镜像安装 nimblephysics (直连 pythonhosted 超时)
set -u
VENV=/home/liu/venv-b3d
PY="$VENV/bin/python"
UV=/home/liu/.local/bin/uv

echo "===== 当前状态 ====="
"$PY" --version
"$PY" -c "import torch; print('torch', torch.__version__)" 2>&1 | tail -1

echo
echo "===== 依次尝试镜像源安装 nimblephysics==0.10.52 ====="
MIRRORS=(
  "https://pypi.tuna.tsinghua.edu.cn/simple"
  "https://mirrors.aliyun.com/pypi/simple"
  "https://mirrors.ustc.edu.cn/pypi/simple"
  "https://pypi.org/simple"
)
ok=0
for m in "${MIRRORS[@]}"; do
  echo "--- 尝试: $m ---"
  if "$UV" pip install --python "$PY" --no-deps \
        --index-url "$m" --timeout 120 \
        nimblephysics==0.10.52 >/tmp/nm.log 2>&1; then
    echo "成功: $m"; ok=1; break
  else
    echo "失败: $(grep -oE 'cause: [^(]*' /tmp/nm.log | tail -1)"
  fi
done

if [ $ok -eq 0 ]; then
  echo; echo "所有镜像均失败; 最后错误:"; tail -6 /tmp/nm.log; exit 1
fi

echo
echo "===== 补齐 nimblephysics 运行期依赖 ====="
for m in "${MIRRORS[@]}"; do
  if "$UV" pip install --python "$PY" --index-url "$m" --timeout 120 \
        numpy scipy >/tmp/dp.log 2>&1; then
    echo "依赖安装成功: $m"; break
  fi
done
"$PY" -m pip list 2>/dev/null | grep -iE "nimble|torch|numpy|scipy"

echo
echo "===== 实测: nimblephysics 打开 AB06_split0.b3d ====="
cat > /tmp/t4.py <<'PYEOF'
import nimblephysics as nimble
p = "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d"
s = nimble.biomechanics.SubjectOnDisk(p)
print("  打开成功:", p.split("/")[-1])
for label, fn in (("sex", s.getBiologicalSex), ("height", s.getHeightM),
                  ("mass", s.getMassKg)):
    try: print("  %-7s = %s" % (label, fn()))
    except Exception as e: print("  %-7s 异常: %s" % (label, e))
print("  trial 数 =", s.getNumTrials())
print("  DOF 数   =", s.getNumDofs())
print("  trial0   =", s.getTrialName(0), "| 帧数", s.getTrialLength(0))
PYEOF
"$PY" /tmp/t4.py 2>&1 | tail -15
echo
echo "解释器: $PY"
