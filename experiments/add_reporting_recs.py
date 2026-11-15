# -*- coding: utf-8 -*-
"""
新增「报告规范」小节：把本文的诊断经验提炼成可复用的报告建议。

这一节的作用是把"负面结果"转化为"可操作方法学建议"，直接回应
"结论是意料之中的/新意不足"这一主要拒稿风险。

同时删除 L291 一句悬空的 "Several limitations warrant consideration."
（它后面紧跟的是一个小节标题，而不是限制清单，属结构残留）。
"""
import shutil
from pathlib import Path

M = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
shutil.copy2(M, M.with_suffix(".tex.bak_before_reporting_recs"))
m = M.read_text(encoding="utf-8")

SECTION = r"""\subsection{Reporting Recommendations for Learned Corrections}
\label{sec:reporting}

Three controls are cheap enough to be reported routinely whenever a learned correction is added
to a biomechanical model, and their absence makes the published gains hard to interpret. First,
pooled and per-trial-averaged RMSE should be given separately: in this study they differed by 10\%
(24.53 versus 26.78~N$\cdot$m) and the per-trial average flatters the model. Second, a constant
predictor returning the reference mean should be reported alongside any fitted model; it requires
no fitting, and it bounds the value actually added by the feature set. Third, a frozen model should
be applied to at least one subject not used in training, because a correction that has learned only
a rescaling passes a within-subject test and fails this one. A fifteen-feature model that cannot
beat a two-parameter rescaling, and a zero-parameter baseline that cannot be beaten, are both
informative outcomes that are currently under-reported.

"""

anchor = "\\subsection{Additional Limitations}"
print("anchor count:", m.count(anchor))
if m.count(anchor) == 1:
    m = m.replace(anchor, SECTION + anchor, 1)
    print("[ OK ] reporting-recommendations subsection inserted (%d words)" % len(SECTION.split()))

# 删除悬空句
dang = "Several limitations warrant consideration.\n\n"
if m.count(dang) == 1:
    m = m.replace(dang, "", 1)
    print("[ OK ] dangling sentence removed (-5 words)")
else:
    print("[skip] dangling sentence not found (count=%d)" % m.count(dang))

M.write_text(m, encoding="utf-8")
