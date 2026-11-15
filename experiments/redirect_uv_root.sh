#!/usr/bin/env bash
# redirect_uv_root.sh — 迁移 root 的 uv 缓存 (758M) 到 E 盘并清除
set -u
DEST=/mnt/e/WSL/cache/uv
SRC=/root/.cache/uv

echo "===== 迁移前 ====="
du -sh "$SRC" "$DEST" 2>/dev/null | sed 's/^/  /'

echo
echo "===== 合并 $SRC -> $DEST ====="
mkdir -p "$DEST"
if [ -d "$SRC" ]; then
  cp -a "$SRC"/. "$DEST"/ 2>/dev/null && echo "  复制完成"
  rm -rf "$SRC" && echo "  已删除 $SRC"
else
  echo "  $SRC 不存在"
fi

echo
echo "===== 清理 root 下其余缓存 ====="
du -sh /root/.cache 2>/dev/null | sed 's/^/  /'
find /root/.cache -mindepth 1 -maxdepth 1 -exec rm -rf {} + 2>/dev/null
echo "  清空后: $(du -sh /root/.cache 2>/dev/null | cut -f1)"

echo
echo "===== 结果 ====="
echo "  E 盘 uv 缓存: $(du -sh "$DEST" 2>/dev/null | cut -f1)"
echo "  C 盘残留检查:"
for d in /root/.cache/uv /root/.cache/pip /home/liu/.cache/uv; do
  [ -e "$d" ] && echo "    $d 仍存在" || echo "    $d 已移除"
done
echo
echo "===== venv 完好性确认 ====="
/home/liu/venv-b3d/bin/python -c "import nimblephysics, torch, numpy; print('  nimblephysics OK; torch', torch.__version__, '; numpy', numpy.__version__)" 2>&1 | tail -3
