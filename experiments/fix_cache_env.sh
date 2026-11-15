#!/usr/bin/env bash
# fix_cache_env.sh — 改用 shell profile 设置缓存目录 (wsl.conf 的 [env] 段解析失败)
set -u
PIPC=/mnt/e/WSL/cache/pip
UVC=/mnt/e/WSL/cache/uv
mkdir -p "$PIPC" "$UVC"

echo "===== 1. 移除 /etc/wsl.conf 中有问题的 [env] 段 ====="
cp /etc/wsl.conf /etc/wsl.conf.bak
# 删掉 [env] 段及其后所有内容, 保留前面正确的段
awk '/^\[env\]/{exit} {print}' /etc/wsl.conf.bak > /etc/wsl.conf
echo "  --- 清理后的 /etc/wsl.conf ---"
sed 's/^/    /' /etc/wsl.conf

echo
echo "===== 2. 写入 profile 脚本 ====="
cat > /etc/profile.d/00-dsh-cache.sh <<EOF
# 把 pip / uv 缓存放到 E 盘, 避免占用 C 盘
export PIP_CACHE_DIR=$PIPC
export UV_CACHE_DIR=$UVC
EOF
chmod 644 /etc/profile.d/00-dsh-cache.sh
echo "  /etc/profile.d/00-dsh-cache.sh"
sed 's/^/    /' /etc/profile.d/00-dsh-cache.sh

echo
echo "===== 3. root 与 liu 的 .bashrc 各加一行 (覆盖非 login shell) ====="
for rc in /root/.bashrc /home/liu/.bashrc; do
  if [ -f "$rc" ]; then
    sed -i '/dsh-cache/d; /PIP_CACHE_DIR/d; /UV_CACHE_DIR/d' "$rc"
    printf '\n# dsh: pip/uv 缓存指向 E 盘\n[ -f /etc/profile.d/00-dsh-cache.sh ] && . /etc/profile.d/00-dsh-cache.sh\n' >> "$rc"
    echo "  已更新 $rc"
  fi
done
chown liu:liu /home/liu/.bashrc 2>/dev/null || true

echo
echo "===== 4. 验证 (新 shell) ====="
echo "  root 视角:"
bash -lc 'echo "    PIP_CACHE_DIR=$PIP_CACHE_DIR"; echo "    UV_CACHE_DIR=$UV_CACHE_DIR"'
echo "  liu 视角:"
su - liu -c 'echo "    PIP_CACHE_DIR=$PIP_CACHE_DIR"; echo "    UV_CACHE_DIR=$UV_CACHE_DIR"' 2>/dev/null || \
  runuser -u liu -- bash -lc 'echo "    PIP_CACHE_DIR=$PIP_CACHE_DIR"; echo "    UV_CACHE_DIR=$UV_CACHE_DIR"'

echo
echo "===== 5. pip 报告的缓存目录 ====="
echo "  root: $(pip cache dir 2>/dev/null)"
su - liu -c 'pip cache dir' 2>/dev/null | sed 's/^/  liu : /' || true
