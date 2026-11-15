#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_cn_crefs.py — 修复中文稿中字面量 "\\r\\ref{...}" 损坏
================================================================================
损坏来源: 早期批量替换脚本的替换串里 "\\r" 被写成字面反斜杠+r, 于是文件中出现
          字面量 \r\ref{X}. TeX 把 \r 当作未定义控制序列 -> "Missing number"
          -> 编译在第 3 页中止, 后续内容全部丢失.
修复:     字面量替换 (不使用正则替换串, 避免组引用歧义).
"""
import io, os, re

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
B = "\\"
BAD = B + "r" + B + "ref{"          # 损坏形态
GOOD = B + "ref{"                   # 正确形态

# 冗余的"裸编号 + 真引用" -> 只留真引用 (字面量, 无正则)
DEDUP = [
    ("（图~1）（图~" + GOOD, "（图~" + GOOD),
    ("（图~2）（图~" + GOOD, "（图~" + GOOD),
    ("（图~3）（图~" + GOOD, "（图~" + GOOD),
    ("（图~4）（图~" + GOOD, "（图~" + GOOD),
    ("（图~5）（图~" + GOOD, "（图~" + GOOD),
    ("（图~6）（图~" + GOOD, "（图~" + GOOD),
    ("（表~1）（表~" + GOOD, "（表~" + GOOD),
    ("（表~2）（表~" + GOOD, "（表~" + GOOD),
    ("（表~3）（表~" + GOOD, "（表~" + GOOD),
]

report = {}
for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    p = os.path.join(D, fn)
    t = io.open(p, encoding="utf-8", newline="").read()
    n_bad = t.count(BAD)
    t = t.replace(BAD, GOOD)
    n_dedup = 0
    for a, b in DEDUP:
        c = t.count(a)
        if c:
            t = t.replace(a, b)
            n_dedup += c
    # "表~" 后紧跟换行再接 \ref -> 连成一行, 避免断行
    n_join = 0
    for lbl in ("表~", "图~"):
        for nl in ("\r\n", "\n"):
            while (lbl + nl + GOOD) in t:
                t = t.replace(lbl + nl + GOOD, lbl + GOOD)
                n_join += 1
    io.open(p, "w", encoding="utf-8", newline="").write(t)
    report[fn] = (n_bad, n_dedup, n_join)

print("修复结果:")
for fn, (a, b, c) in report.items():
    print("  %-20s 修复 \\r\\ref %2d 处; 合并冗余引用 %d 处; 连接断行 %d 处" % (fn, a, b, c))

print("\n验证:")
for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    t = io.open(os.path.join(D, fn), encoding="utf-8", newline="").read()
    print("  %-20s 残留 \\r\\ref=%d ; 残留 (图~N)(图~\\ref=%d ; 裸编号引用=%d"
          % (fn, t.count(BAD),
             len(re.findall(r"（图~\d+）（图~" + re.escape(GOOD), t)),
             len(re.findall(r"（[图表]~\d+）", t))))
