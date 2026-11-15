#!/usr/bin/env bash
# check_build_tools.sh — 检查 nimblephysics 构建所需工具链
set -u
echo "=== 编译工具 ==="
for c in gcc g++ cmake make ninja git pkg-config python3 pip3; do
  p=$(command -v "$c" 2>/dev/null || true)
  if [ -n "$p" ]; then
    v=$("$c" --version 2>/dev/null | head -1)
    printf '  %-12s OK   %s\n' "$c" "$v"
  else
    printf '  %-12s MISSING\n' "$c"
  fi
done

echo
echo "=== gcc 版本是否够新 (需 >= 9) ==="
g++ -dumpversion 2>/dev/null || echo "  无法获取"

echo
echo "=== 关键开发库 ==="
for pkg in eigen3 libprotobuf-dev protobuf-compiler libboost-all-dev libassimp-dev \
           libtinyxml2-dev libfcl-dev liboctomap-dev liburdfdom-dev libnlopt-dev \
           libipopt-dev coinor-libipopt-dev pybind11-dev; do
  if dpkg -s "$pkg" >/dev/null 2>&1; then
    printf '  %-26s INSTALLED\n' "$pkg"
  else
    printf '  %-26s 未安装\n' "$pkg"
  fi
done

echo
echo "=== 源码构建脚本 ==="
N=/mnt/e/muscle/ke9.0/nimblephysics-master
for f in setup.py CMakeLists.txt ci; do
  if [ -e "$N/$f" ]; then printf '  %-16s 存在\n' "$f"; else printf '  %-16s 缺失\n' "$f"; fi
done

echo
echo "=== setup.py 中声明的依赖 ==="
sed -n '1,60p' "$N/setup.py" 2>/dev/null | grep -nE "install_requires|classifiers|python_requires|name=|version=" || true
grep -nE "install_requires" -A 12 "$N/setup.py" 2>/dev/null || true

echo
echo "=== CI 构建脚本 (参考官方编译方式) ==="
ls -1 "$N/ci" 2>/dev/null | head -20

echo
echo "=== VERSION ==="
cat "$N/VERSION.txt" 2>/dev/null || echo "(无)"
