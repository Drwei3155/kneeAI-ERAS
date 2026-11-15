#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
precommit_check.py — 提交前体积与敏感文件检查
================================================================================
检查 git 将要提交的内容里是否含:
  * .b3d 数据文件或 paper-references 目录 (版权/体积)
  * >5 MB 的大文件
  * .bak 备份
  * .venv / node_modules
"""
import subprocess, os, sys

REPO = r"E:\muscle\ke9.0\kneeAI-ERAS"
os.chdir(REPO)

def run(args):
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", shell=False)
    return r.stdout or ""

out = run(["git", "status", "--porcelain", "--untracked-files=all"])
entries = []
for line in out.splitlines():
    if len(line) < 4:
        continue
    status, path = line[:2], line[3:].strip().strip('"')
    if " -> " in path:
        path = path.split(" -> ")[-1]
    entries.append((status, path))

print("待提交条目: %d" % len(entries))
print()

BAD_PAT = [".b3d", "paper-references", ".venv", "node_modules", ".bak",
           "ext4.vhdx", ".dsh-tmp"]
bad = [e for e in entries if any(p in e[1].lower().replace("\\", "/") for p in BAD_PAT)]
print("一、敏感路径命中: %d" % len(bad))
for s, p in bad:
    print("   %s %s" % (s, p))
print()

BIG = 5 * 1024 * 1024
big = []
for s, p in entries:
    fp = os.path.join(REPO, p)
    try:
        sz = os.path.getsize(fp)
    except OSError:
        continue          # 目录
    if sz > BIG:
        big.append((sz, p))
print("二、>5 MB 的文件: %d" % len(big))
for sz, p in sorted(big, reverse=True):
    print("   %7.1f MB  %s" % (sz / 1024 / 1024, p))
print()

# 按扩展名统计
from collections import Counter
c = Counter(os.path.splitext(p)[1].lower() or "(无扩展名)" for _, p in entries)
print("三、按扩展名统计:")
for ext, n in c.most_common():
    print("   %-14s %d" % (ext, n))
print()

# 明确列出中文稿与 bbl
print("四、关键产出是否在列:")
for key in ("CJTER_Chinese/main_Chinese.tex", "CJTER_Chinese/main_CJTER.tex",
            "manuscript_frontiers/main.bbl", ".gitignore"):
    hit = [p for _, p in entries if key.replace("/", os.sep) in p or key in p]
    print("   %-44s %s" % (key, "在列" if hit else "**不在列**"))

sys.exit(0 if (not bad and not big) else 1)
