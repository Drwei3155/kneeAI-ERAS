#!/usr/bin/env bash
# nimble_final.sh — 用 pip + 国内镜像装 nimblephysics (uv 不支持 --timeout)
set -u
VENV=/home/liu/venv-b3d
PY="$VENV/bin/python"

echo "===== 环境 ====="
"$PY" --version
"$PY" -m pip --version 2>&1 | head -1
"$PY" -c "import torch; print('torch', torch.__version__)" 2>&1 | tail -1

MIRRORS=(
  "https://pypi.tuna.tsinghua.edu.cn/simple"
  "https://mirrors.aliyun.com/pypi/simple"
  "https://mirrors.ustc.edu.cn/pypi/simple"
  "https://pypi.org/simple"
)

echo
echo "===== 安装 nimblephysics==0.10.52 (--no-deps) ====="
ok=0
for m in "${MIRRORS[@]}"; do
  echo "--- $m ---"
  if "$PY" -m pip install --no-deps --timeout 90 --retries 3 \
        -i "$m" nimblephysics==0.10.52 >/tmp/nm2.log 2>&1; then
    echo "  成功"; ok=1; break
  else
    echo "  失败: $(grep -oE '(ERROR|error)[^ ]* [^ ]*' /tmp/nm2.log | tail -1)"
  fi
done
if [ $ok -eq 0 ]; then echo; echo "全部失败; 日志尾:"; tail -8 /tmp/nm2.log; exit 1; fi

echo
echo "===== 补齐依赖 numpy scipy ====="
for m in "${MIRRORS[@]}"; do
  if "$PY" -m pip install --timeout 90 -i "$m" numpy scipy >/tmp/dp2.log 2>&1; then
    echo "  成功: $m"; break
  fi
done

echo
echo "===== 已装包 ====="
"$PY" -m pip list 2>/dev/null | grep -iE "nimble|torch|numpy|scipy"

echo
echo "===== 实测 nimblephysics 打开 AB06_split0.b3d ====="
cat > /tmp/t5.py <<'PYEOF'
import nimblephysics as nimble
p = "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d"
s = nimble.biomechanics.SubjectOnDisk(p)
print("  打开成功:", p.split("/")[-1])
for label, fn in (("sex", s.getBiologicalSex), ("height", s.getHeightM),
                  ("mass", s.getMassKg)):
    try: print("  %-7s = %s" % (label, fn()))
    except Exception as e: print("  %-7s 异常: %s" % (label, e))
print("  trial 数 =", s.getNumTrials(), " DOF 数 =", s.getNumDofs())
print("  trial0   =", s.getTrialName(0), "| 帧数", s.getTrialLength(0))
PYEOF
"$PY" /tmp/t5.py 2>&1 | tail -15
echo
echo "解释器: $PY"
