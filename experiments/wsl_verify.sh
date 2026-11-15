#!/usr/bin/env bash
# wsl_verify.sh — 修复 WSL 环境并核验工具链
set -u

echo "===== 1. 修复 WSL 环境继承 / systemd ====="
if [ ! -f /etc/wsl.conf ]; then
  cat > /etc/wsl.conf <<'EOF'
[user]
default=liu

[interop]
appendWindowsPath=true
enabled=true

[boot]
systemd=true
EOF
  echo "已写入 /etc/wsl.conf"
else
  echo "/etc/wsl.conf 已存在:"; cat /etc/wsl.conf
fi

echo
echo "===== 2. 工具链核验 (login shell) ====="
for c in sudo python3 pip3 curl wget git unzip; do
  p="$(command -v "$c" 2>/dev/null || true)"
  if [ -n "$p" ]; then printf '  %-8s OK   %s\n' "$c" "$p"; else printf '  %-8s MISSING\n' "$c"; fi
done

echo
echo "===== 3. 环境 ====="
printf '  whoami   = %s\n' "$(whoami)"
printf '  HOME     = %s\n' "$HOME"
printf '  python3  = %s\n' "$(python3 --version 2>&1)"
printf '  pip3     = %s\n' "$(pip3 --version 2>&1 | cut -c1-60)"
printf '  sudo 测试= %s\n' "$(sudo -n whoami 2>&1)"

echo
echo "===== 4. 文件系统挂载 (能否读 Windows 盘) ====="
for m in /mnt/c /mnt/e /mnt/d; do
  if [ -d "$m" ]; then printf '  %-8s 可访问\n' "$m"; else printf '  %-8s 未挂载\n' "$m"; fi
done

echo
echo "===== 5. 关键路径: 能否从 WSL 看到你的项目 ====="
PROJ=/mnt/e/muscle/ke9.0/kneeAI-ERAS
if [ -d "$PROJ" ]; then
  echo "  $PROJ 存在"
  echo "  其中 py 文件数: $(find "$PROJ" -maxdepth 2 -name '*.py' 2>/dev/null | wc -l)"
else
  echo "  $PROJ 不存在 — 需检查 /mnt/e 挂载"
fi
B3D=/mnt/e/muscle/ke9.0/open\ source\ data
if [ -d "$B3D" ]; then
  echo "  b3d 数据目录存在, 文件数: $(find "$B3D" -name '*.b3d' 2>/dev/null | wc -l)"
else
  echo "  b3d 数据目录不存在"
fi
