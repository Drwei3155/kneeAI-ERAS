# -*- coding: utf-8 -*-
"""fix_page_counts.py — 更新补充材料页数（9→10）"""
import io

edits = [
    ("E:/muscle/ke9.0/kneeAI-ERAS/experiments/make_submission_checklist.py",
     [("\u0062\u8865\u5145\u6750\u6599 | 9 | 226 KB |", "\u8865\u5145\u6750\u6599 | 10 | 227 KB |")]),
    ("E:/muscle/ke9.0/kneeAI-ERAS/experiments/manuscript_frontiers/\u6295\u7a3f\u524d\u5168\u9762\u5ba1\u6821\u62a5\u544a.md",
     [("\uff08S1\u2013S13\uff0c9 \u9875\uff09", "\uff08S1\u2013S13\uff0c10 \u9875\uff09"),
      ("\u8865\u5145\u6750\u6599 | S1\u2013S13 | \u2705\uff089 \u9875\uff09", "\u8865\u5145\u6750\u6599 | S1\u2013S13 | \u2705\uff0810 \u9875\uff09")]),
    ("E:/muscle/ke9.0/kneeAI-ERAS/experiments/manuscript_frontiers/\u4fee\u8ba2\u6267\u884c\u62a5\u544a_v3.md",
     [("\u8865\u5145 9 \u9875", "\u8865\u5145 10 \u9875")]),
]
for p, reps in edits:
    t = io.open(p, encoding="utf-8").read()
    for o, n in reps:
        c = t.count(o)
        print(p.split("/")[-1], c, repr(o[:22]))
        if c == 1:
            t = t.replace(o, n)
    io.open(p, "w", encoding="utf-8", newline="\n").write(t)
print("done")
