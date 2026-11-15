# -*- coding: utf-8 -*-
"""
把「报告规范」小节压缩，并去掉局限性段中重复出现的 AB07 数值。

目标：正文回到 12,000 词以内。
"""
import shutil
from pathlib import Path

M = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
shutil.copy2(M, M.with_suffix(".tex.bak_before_trim_after_recs"))
m = M.read_text(encoding="utf-8")

OLD_SEC = r"""Three controls are cheap enough to be reported routinely whenever a learned correction is added
to a biomechanical model, and their absence makes the published gains hard to interpret. First,
pooled and per-trial-averaged RMSE should be given separately: in this study they differed by 10\%
(24.53 versus 26.78~N$\cdot$m) and the per-trial average flatters the model. Second, a constant
predictor returning the reference mean should be reported alongside any fitted model; it requires
no fitting, and it bounds the value actually added by the feature set. Third, a frozen model should
be applied to at least one subject not used in training, because a correction that has learned only
a rescaling passes a within-subject test and fails this one. A fifteen-feature model that cannot
beat a two-parameter rescaling, and a zero-parameter baseline that cannot be beaten, are both
informative outcomes that are currently under-reported."""

NEW_SEC = r"""Three controls are cheap enough to report routinely when a learned correction is added to a
biomechanical model. First, pooled and per-trial-averaged RMSE separately: here they differed by
10\% (24.53 versus 26.78~N$\cdot$m), and the per-trial average flatters the model. Second, a
constant predictor returning the reference mean, which requires no fitting and bounds the value
added by the feature set. Third, a frozen model applied to a subject not used in training, because
a correction that has learned only a rescaling passes a within-subject test and fails this one. A
fifteen-feature model that cannot beat a two-parameter rescaling, and a zero-parameter baseline
that cannot be beaten, are both informative outcomes."""

OLD_LIM = (r"""On AB07, knee moment RMSE was 30.91~$\pm$~9.09~N$\cdot$m (vs.\ 53.22~N$\cdot$m for AB06 without """
           r"""GBM), within-trial ICC(2,1) = 0.055, and Pearson~$r$ = 0.081~$\pm$~0.225. This cross-subject """
           r"""comparison yields two observations. First, within-trial agreement was low for both subjects """
           r"""(ICC(2,1) = 0.107 for AB06, 0.055 for AB07), so there is no evidence that the physical Hill-type """
           r"""model reproduces the reference moment waveform in either case; the between-subject consistency """
           r"""lies in the low level of agreement, not in a preserved temporal structure. Second, the """
           r"""frame-level correlation was low in both subjects and lower in AB07, and the systematic """
           r"""peak-moment overestimation differed substantially in magnitude between them: the physical model """
           r"""overestimated AB06's mean peak knee extension torque by 87\% (142.3 vs.\ 75.9~N$\cdot$m ground """
           r"""truth) and AB07's by 36\% (85.6 vs.\ 62.8~N$\cdot$m).""")

NEW_LIM = (r"""On AB07, knee moment RMSE was 30.91~$\pm$~9.09~N$\cdot$m (vs.\ 53.22~N$\cdot$m for AB06 without """
           r"""GBM) and within-trial ICC(2,1) = 0.055. Two observations follow. First, agreement was low for """
           r"""both subjects (ICC(2,1) = 0.107 for AB06), so there is no evidence that the physical Hill-type """
           r"""model reproduces the reference waveform in either case; the between-subject consistency lies in """
           r"""the low level of agreement, not in a preserved temporal structure. Second, the systematic """
           r"""peak-moment overestimation differed substantially in magnitude: 87\% for AB06 (142.3 vs.\ """
           r"""75.9~N$\cdot$m) and 36\% for AB07 (85.6 vs.\ 62.8~N$\cdot$m).""")

for old, new, lab in [(OLD_SEC, NEW_SEC, "报告规范小节压缩"), (OLD_LIM, NEW_LIM, "局限性段去重复")]:
    n = m.count(old)
    if n != 1:
        print("  [SKIP] %-18s found %d" % (lab, n))
        continue
    m = m.replace(old, new)
    print("  [ OK ] %-18s %+d words" % (lab, len(new.split()) - len(old.split())))

M.write_text(m, encoding="utf-8")
