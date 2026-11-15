#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fill_cn_author_contrib.py — 中文稿作者贡献声明 (按英文内容翻译, 替换占位符)
================================================================================
英文现文:
  LXW (Liu Xiaowei): Conceptualisation, Methodology, Software, Validation, Formal
      Analysis, Investigation, Data Curation, Writing — Original Draft, Visualisation.
  LYP (Lin Yepeng): Methodology, Software, Validation, Writing — Review & Editing.
  LZQ (Liu Ziqing): Conceptualisation, Supervision, Project Administration,
      Funding Acquisition, Writing — Review & Editing.
  所有作者已阅读并批准最终稿件。
"""
import io, os, sys

ZH = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"

NEW_BODY = (
"刘小卫（LXW）：概念化、方法学、软件开发、验证、形式化分析、调查、数据管理、初稿撰写、可视化。"
"林烨澎（LYP）：方法学、软件开发、验证、审阅与编辑。"
"刘子卿（LZQ）：概念化、监督、项目管理、经费获取、审阅与编辑。"
"所有作者已阅读并批准最终稿件。"
)

PLACEHOLDERS = [
 "[作者姓名首字母]：概念化、方法学、软件开发、验证、形式化分析、调查、数据管理、初稿撰写、审阅与编辑、可视化、项目管理。所有作者已阅读并批准最终稿件。",
]

for f in ("main_Chinese.tex", "main_CJTER.tex"):
    p = os.path.join(ZH, f)
    t = io.open(p, encoding="utf-8", newline="").read()
    done = False
    for ph in PLACEHOLDERS:
        if ph in t:
            t = t.replace(ph, NEW_BODY, 1); done = True
            break
    if not done:
        # 宽松匹配: 找含占位符的那一行整段替换
        import re
        m = re.search(r"\[作者姓名首字母\][^\n]*", t)
        if m:
            t = t[:m.start()] + NEW_BODY + t[m.end():]
            done = True
    if done:
        io.open(p, "w", encoding="utf-8", newline="").write(t)
        print("%-20s 作者贡献声明已补齐" % f)
    else:
        print("%-20s [未找到占位符]" % f)

# 验证
print()
for f in ("main_Chinese.tex", "main_CJTER.tex"):
    t = io.open(os.path.join(ZH, f), encoding="utf-8", newline="").read()
    print("  %-20s 残留占位符 %d 处; 含三位作者 %s"
          % (f, t.count("[作者姓名首字母]"),
             all(x in t for x in ("刘小卫", "林烨澎", "刘子卿"))))
