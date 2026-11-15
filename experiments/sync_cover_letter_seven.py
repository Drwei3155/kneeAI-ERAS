# -*- coding: utf-8 -*-
"""
更新封面信：从"两例"改为七例，并写入最强的七例证据（常数预测器 6/7）。

改写幅度控制在近似字数内，避免封面信从 3 页涨到 4 页。
"""
import shutil
from pathlib import Path

C = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\cover_letter.tex")
shutil.copy2(C, C.with_suffix(".tex.bak_before_seven_sync"))
t = C.read_text(encoding="utf-8")

OLD1 = r"""  \item \textbf{Neither the waveform nor its amplitude transfers.} Within-trial
        agreement with inverse dynamics was poor in both subjects (ICC(2,1) 0.144
        and 0.055), and the uncorrected physical model overestimated peak knee
        extension moments by 87\% and 36\%. Residual correction reduced average
        error through amplitude compression rather than waveform recovery: it
        converted the first subject's overestimation into a 26.4\% underestimation
        while the frame-level correlation fell from 0.283 to 0.226."""

NEW1 = r"""  \item \textbf{Neither the waveform nor its amplitude transfers.} Within-trial
        agreement with inverse dynamics remained poor after correction (ICC(2,1)
        0.144 for AB06), and the uncorrected physical model overestimated peak
        knee extension moments by 87\% and 36\%. Across seven subjects the
        correction lowered pooled RMSE in every case, yet improved within-trial
        agreement in only four and frame-level correlation in only four: this is
        bias correction, not waveform recovery."""

OLD2 = r"""  \item \textbf{The learned correction does not transfer across subjects.} Applied
        without retraining to a second subject, it lowered pooled RMSE from 30.91
        to 19.51~N$\cdot$m, yet drove within-trial agreement to $-0.046$ and
        reversed the sign of both the correlation and the per-trial slope. A
        two-parameter linear rescaling of the physical model's own output
        reproduces the fitted model to within 0.2\%, so the correction reduces to a
        subject-specific scale factor rather than a state-dependent error model."""

NEW2 = r"""  \item \textbf{The learned correction does not transfer across subjects.} Applied
        without retraining to six further subjects (593 trials) it lowered pooled
        RMSE in every case, yet a constant predictor --- one carrying no waveform
        information whatsoever --- outperformed it in six of seven subjects, as did
        a per-subject two-parameter rescaling. In the same-domain ablation a
        two-parameter rescaling reproduces the fitted model to within 0.2\%, so the
        correction reduces to a subject-specific scale factor rather than a
        state-dependent error model."""

for old, new, lab in ((OLD1, NEW1, "第 1 条：两例 -> 七例"),
                      (OLD2, NEW2, "第 2 条：第二受试者 -> 六例 + 常数预测器")):
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-34s found %d" % (lab, n))
        continue
    t = t.replace(old, new)
    print("  [ OK ] %-34s %+d words" % (lab, len(new.split()) - len(old.split())))

C.write_text(t, encoding="utf-8")
