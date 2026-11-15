#!/usr/bin/env bash
# show_paths.sh — 列出 torch / nimblephysics 的所有相关路径与体积
set -u
VENV=/home/liu/venv-b3d
PY="$VENV/bin/python"
SP="$VENV/lib/python3.11/site-packages"

echo "==================== 解释器与 venv ===================="
echo "  venv 根目录      : $VENV"
echo "  解释器           : $PY"
echo "  site-packages    : $SP"
echo "  Python 实际来源  : $(readlink -f "$PY")"

echo
echo "==================== 已安装包（含体积） ===================="
for pkg in nimblephysics torch numpy scipy; do
  if [ -d "$SP/$pkg" ]; then
    sz=$(du -sh "$SP/$pkg" 2>/dev/null | cut -f1)
    printf '  %-16s %-10s %s\n' "$pkg" "$sz" "$SP/$pkg"
  else
    printf '  %-16s %s\n' "$pkg" "(未在 site-packages 找到)"
  fi
done

echo
echo "==================== torch 细节 ===================="
"$PY" - <<'PYEOF'
import torch, os
print("  版本        :", torch.__version__)
print("  torch 包路径:", os.path.dirname(torch.__file__))
try:
    import torch.version as tv
    print("  CUDA 编译版 :", tv.cuda or "无 (CPU-only 构建)")
except Exception:
    pass
import glob
for d in sorted(glob.glob(os.path.join(os.path.dirname(torch.__file__), "lib", "*.so*")))[:5]:
    print("  lib:", d)
PYEOF

echo
echo "==================== nimblephysics 细节 ===================="
"$PY" - <<'PYEOF'
import nimblephysics as n, os, glob
print("  版本        :", getattr(n, "__version__", "未知"))
print("  包路径      :", os.path.dirname(n.__file__))
base = os.path.dirname(n.__file__)
sos = sorted(glob.glob(os.path.join(base, "**", "*.so*"), recursive=True))
print("  原生库数量  :", len(sos))
for s in sos[:6]:
    print("    ", s)
PYEOF

echo
echo "==================== 下载缓存位置（可安全删除以省空间） ===================="
for d in /home/liu/.cache/pip /home/liu/.cache/uv /root/.cache/pip /tmp/pip-unpack-* /tmp/pip-*; do
  if [ -e "$d" ]; then
    printf '  %-34s %s\n' "$d" "$(du -sh "$d" 2>/dev/null | cut -f1)"
  fi
done

echo
echo "==================== 占空间总览 ===================="
echo "  venv 总计        : $(du -sh "$VENV" 2>/dev/null | cut -f1)"
echo "  uv 的 Python     : $(du -sh /home/liu/.local/share/uv/python 2>/dev/null | cut -f1)"
echo "  WSL 磁盘文件     : $(ls -lh /mnt/e/WSL/Ubuntu/ext4.vhdx 2>/dev/null | awk '{print $5}')  (E:\\WSL\\Ubuntu\\ext4.vhdx)"

echo
echo "==================== Windows 侧访问方式 ===================="
echo "  资源管理器 : \\\\wsl\$\\Ubuntu\\home\\liu\\venv-b3d"
echo "  直接用脚本 : wsl -d Ubuntu -- /home/liu/venv-b3d/bin/python <脚本>"
echo "  或先激活   : wsl -d Ubuntu -- bash -lc 'source /home/liu/venv-b3d/bin/activate && python <脚本>'"
