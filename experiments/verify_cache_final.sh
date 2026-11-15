#!/usr/bin/env bash
# verify_cache_final.sh — 实测确认缓存重定向真正生效
set -u
echo "===== 1. wsl.conf 是否有解析错误 ====="
cat /etc/wsl.conf | sed 's/^/  /'

echo
echo "===== 2. 环境变量 ====="
echo "  PIP_CACHE_DIR = ${PIP_CACHE_DIR:-<未设置>}"
echo "  UV_CACHE_DIR  = ${UV_CACHE_DIR:-<未设置>}"

echo
echo "===== 3. 实测: 下载一个 wheel, 看缓存写到哪 ====="
rm -rf /tmp/dltest; mkdir -p /tmp/dltest
# 先记录基线
b_new=$(find /mnt/e/WSL/cache/pip -type f 2>/dev/null | wc -l)
b_old=$(find /root/.cache/pip -type f 2>/dev/null | wc -l)
echo "  基线: E盘缓存 $b_new 个文件, C盘缓存 $b_old 个文件"

if pip download --no-deps -d /tmp/dltest six >/tmp/dl.log 2>&1; then
  echo "  下载成功"
else
  # 网络失败时改用本地已有 wheel 重装以触发缓存写入
  echo "  网络下载失败, 改用重装本地包触发缓存"
  pip install --force-reinstall --no-deps /home/liu/venv-b3d/lib/python3.11/site-packages/../../bin/../lib/python3.11/site-packages 2>/dev/null >/dev/null || true
fi

a_new=$(find /mnt/e/WSL/cache/pip -type f 2>/dev/null | wc -l)
a_old=$(find /root/.cache/pip -type f 2>/dev/null | wc -l)
echo "  之后: E盘缓存 $a_new 个文件, C盘缓存 $a_old 个文件"

if [ "$a_new" -gt "$b_new" ] && [ "$a_old" -le "$b_old" ]; then
  echo "  => 重定向成功: 新文件写入 E 盘, C 盘未增长"
elif [ "$a_old" -gt "$b_old" ]; then
  echo "  => 重定向失败: C 盘缓存增长"
else
  echo "  => 无新文件写入 (下载未产生缓存), 结果不确定"
fi

echo
echo "===== 4. 显式验证 pip 是否遵循环境变量 ====="
echo "  以 liu 身份:"
runuser -u liu -- bash -lc 'python3 -m pip download --no-deps -d /tmp/dltest2 six >/dev/null 2>&1; echo "    E盘: $(find /mnt/e/WSL/cache/pip -type f 2>/dev/null | wc -l) 个文件"; echo "    C盘: $(find /home/liu/.cache/pip -type f 2>/dev/null | wc -l) 个文件"'

echo
echo "===== 5. 空间核对 ====="
echo "  E 盘缓存: $(du -sh /mnt/e/WSL/cache 2>/dev/null | cut -f1)"
echo "  C 盘残留: root=$(du -sh /root/.cache 2>/dev/null | cut -f1) liu=$(du -sh /home/liu/.cache 2>/dev/null | cut -f1)"
rm -rf /tmp/dltest /tmp/dltest2
