#!/usr/bin/env bash
# finalize_cache.sh — 收拾缓存: 删掉多余的 /mnt/e 副本, 改回默认(在 E 盘 vhdx 内)
set -u

echo "===== 事实核对: WSL 文件系统在哪个盘 ====="
echo "  ext4.vhdx 位置: $(ls -lh /mnt/e/WSL/Ubuntu/ext4.vhdx 2>/dev/null | awk '{print $NF, "("$5")"}')"
echo "  -> WSL 的 / (含 /root /home/liu) 全部存放在该 vhdx 内 = E 盘"
echo

echo "===== 1. 删除我上一步搬到 /mnt/e/WSL/cache 的副本 ($(du -sh /mnt/e/WSL/cache 2>/dev/null | cut -f1)) ====="
echo "  理由: 它本来就是 ext4.vhdx(E盘) 里的东西, 搬出来既不省盘也不省空间,"
echo "        而且 /mnt/e 走 9p 桥接, 比原生 ext4 慢。"
rm -rf /mnt/e/WSL/cache
echo "  已删除; /mnt/e/WSL 剩余:"
ls -1 /mnt/e/WSL | sed 's/^/    /'

echo
echo "===== 2. 清理 profile 里的重定向 (不再需要) ====="
rm -f /etc/profile.d/00-dsh-cache.sh
for rc in /root/.bashrc /home/liu/.bashrc; do
  [ -f "$rc" ] && sed -i '/dsh-cache/d; /dsh: pip\/uv/d; /PIP_CACHE_DIR/d; /UV_CACHE_DIR/d' "$rc"
done
echo "  已移除 profile 重定向"

echo
echo "===== 3. 让 pip 缓存位置显式且系统级 ====="
cat > /etc/pip.conf <<'EOF'
[global]
cache-dir = /var/cache/pip
EOF
mkdir -p /var/cache/pip
echo "  /etc/pip.conf:"; sed 's/^/    /' /etc/pip.conf
echo "  pip cache dir -> $(pip cache dir 2>/dev/null)"

echo
echo "===== 4. 确认 /etc/wsl.conf 已无解析错误 ====="
sed 's/^/    /' /etc/wsl.conf

echo
echo "===== 5. 验证包完好 + 缓存位置 ====="
for u in root liu; do
  if [ "$u" = root ]; then P=/home/liu/venv-b3d/bin/python; else P=/home/liu/venv-b3d/bin/python; fi
done
/home/liu/venv-b3d/bin/python -c "import nimblephysics, torch, numpy; print('  nimblephysics OK | torch', torch.__version__, '| numpy', numpy.__version__)" 2>&1 | tail -2

echo
echo "===== 6. 空间终态 ====="
echo "  WSL 磁盘: $(ls -lh /mnt/e/WSL/Ubuntu/ext4.vhdx | awk '{print $5}')  (E:\\WSL\\Ubuntu\\ext4.vhdx)"
echo "  E:\\WSL 总占用: $(du -sh /mnt/e/WSL 2>/dev/null | cut -f1)"
