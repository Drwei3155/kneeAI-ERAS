#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diff_tex_backup.py — 比较 main.tex 与其改动前备份，逐行确认只动了目标句。"""
import difflib
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
old = (MF / "main.tex.bak_before_font_data_fix").read_text(encoding="utf-8").splitlines()
new = (MF / "main.tex").read_text(encoding="utf-8").splitlines()

print("old lines=%d  new lines=%d" % (len(old), len(new)))
sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
n_ops = 0
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == "equal":
        continue
    n_ops += 1
    print("\n[%s] old[%d:%d] -> new[%d:%d]" % (tag, i1, i2, j1, j2))
    for k, ln in enumerate(old[i1:i2], start=i1 + 1):
        print("  OLD %d: ...%s..." % (k, ln[:120]))
    for k, ln in enumerate(new[j1:j2], start=j1 + 1):
        print("  NEW %d: ...%s..." % (k, ln[:120]))
print("\nchanged hunks: %d" % n_ops)

# 字符级核对：两条被改行里，去掉目标短语后是否完全相同
import re
o = old[120] if len(old) > 120 else ""
n = new[120] if len(new) > 120 else ""
OLD_P = r"within the 40--90~N$\cdot$m range expected for level-ground walking in a 74.8~kg adult"
NEW_P = r"consistent with the magnitude of the knee extension moment in level walking"
print("\nold line 121 minus phrase == new line 121 minus phrase:",
      o.replace(OLD_P, "") == n.replace(NEW_P, ""))
print("phrase occurrences: old=%d new=%d" % (o.count(OLD_P), n.count(NEW_P)))
