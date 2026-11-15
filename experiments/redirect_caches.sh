#!/usr/bin/env bash
# redirect_caches.sh — 把 WSL 内 pip / uv 缓存重定向到 E 盘
set -u
CACHE_ROOT=/mnt/e/WSL/cache
PIPC="$CACHE_ROOT/pip"
UVC="$CACHE_ROOT/uv"

echo "===== 1. 建立 E 盘缓存目录 ====="
mkdir -p "$PIPC" "$UVC"
echo "  $PIPC"
echo "  $UVC"

echo
echo "===== 2. 迁移已有缓存内容 (省去重新下载) ====="
if [ -d /root/.cache/pip ]; then
  cp -a /root/.cache/pip/. "$PIPC"/ 2>/dev/null && echo "  pip 缓存已迁移"
fi
if [ -d /home/liu/.cache/uv ]; then
  cp -a /home/liu/.cache/uv/. "$UVC"/ 2>/dev/null && echo "  uv 缓存已迁移"
fi
echo "  迁移后 E 盘缓存体积:"
du -sh "$PIPC" "$UVC" 2>/dev/null | sed 's/^/    /'

echo
echo "===== 3. 写入 /etc/wsl.conf 环境变量 ====="
if grep -q '^\[env\]' /etc/wsl.conf 2>/dev/null; then
  echo "  /etc/wsl.conf 已有 [env] 段, 追加变量"
  # 去掉可能已存在的同名行, 再追加
  sed -i '/^PIP_CACHE_DIR=/d; /^UV_CACHE_DIR=/d' /etc/wsl.conf
  printf 'PIP_CACHE_DIR=%s\nUV_CACHE_DIR=%s\n' "$PIPC" "$UVC" >> /etc/wsl.conf
else
  cat >> /etc/wsl.conf <<EOF

[env]
PIP_CACHE_DIR=$PIPC
UV_CACHE_DIR=$UVC
EOF
  echo "  已新增 [env] 段"
fi
echo "  --- 当前 /etc/wsl.conf ---"
sed 's/^/    /' /etc/wsl.conf

echo
echo "===== 4. 删除 C 盘旧址缓存 (已迁移) ====="
rm -rf /root/.cache/pip && echo "  已删除 /root/.cache/pip"
rm -rf /home/liu/.cache/uv && echo "  已删除 /home/liu/.cache/uv"
echo "  剩余 cache 体积:"
du -sh /root/.cache /home/liu/.cache 2>/dev/null | sed 's/^/    /' || echo "    (已清空)"

echo
echo "===== 5. 验证 ====="
echo "  旧位置是否还在:"
for d in /root/.cache/pip /home/liu/.cache/uv; do
  [ -e "$d" ] && echo "    $d 仍存在" || echo "    $d 已移除"
done
echo "  新位置:"
du -sh "$PIPC" "$UVC" 2>/dev/null | sed 's/^/    /'
echo "  E 盘可见性检查:"
ls -d "$PIPC" "$UVC" 2>&1 | sed 's/^/    /'
