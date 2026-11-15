#!/usr/bin/env bash
# install_nimble_cpu2.sh — 修正版: 使用绝对路径, 以 liu 用户的 venv 为目标
set -u
VENV=/home/liu/venv-b3d
PY="$VENV/bin/python"
UV=/home/liu/.local/bin/uv

echo "===== 环境确认 ====="
ls -l "$UV" 2>&1 | tail -1
ls -l "$PY" 2>&1 | tail -1
"$PY" --version 2>&1

echo
echo "===== 步骤1: CPU 版 torch ====="
uv_install() { "$UV" pip install --python "$PY" "$@"; }
uv_install --index-url https://download.pytorch.org/whl/cpu torch >/tmp/torch.log 2>&1
echo "torch rc=$? ; $(tail -3 /tmp/torch.log | tr '\n' ' ')"

echo
echo "===== 步骤2: nimblephysics (--no-deps) ====="
uv_install --no-deps nimblephysics==0.10.52 >/tmp/nimble2.log 2>&1
echo "nimble rc=$? ; $(tail -3 /tmp/nimble2.log | tr '\n' ' ')"

echo
echo "===== 步骤3: 运行时依赖 ====="
uv_install numpy scipy >/tmp/deps.log 2>&1
echo "deps rc=$? ; $(tail -2 /tmp/deps.log | tr '\n' ' ')"

echo
echo "===== 包清单 ====="
"$PY" -m pip list 2>/dev/null | grep -iE "nimble|torch|numpy|scipy" || echo "(pip list 无输出)"

echo
echo "===== 实测: nimblephysics 打开 AB06_split0.b3d ====="
cat > /tmp/t3.py <<'PYEOF'
import nimblephysics as nimble
p = "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d"
s = nimble.biomechanics.SubjectOnDisk(p)
print("  打开成功:", p.split("/")[-1])
for label, fn in (("sex", s.getBiologicalSex), ("height", s.getHeightM),
                  ("mass", s.getMassKg)):
    try: print("  %-7s = %s" % (label, fn()))
    except Exception as e: print("  %-7s 读取异常: %s" % (label, e))
print("  trial 数 =", s.getNumTrials())
print("  DOF 数   =", s.getNumDofs())
print("  trial0   =", s.getTrialName(0), "| 帧数", s.getTrialLength(0))
PYEOF
"$PY" /tmp/t3.py 2>&1 | tail -20

echo
echo "===== 修正 venv 属主 ====="
chown -R liu:liu "$VENV" && echo "已 chown liu:liu $VENV"
echo "完成: $PY"
