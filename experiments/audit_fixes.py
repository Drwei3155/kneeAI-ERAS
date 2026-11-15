# -*- coding: utf-8 -*-
"""audit_fixes.py — 审校中发现的三处口径/措辞修正"""
import io

MF = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
MAIN = MF + r"\main.tex"
COVER = MF + r"\cover_letter.tex"

t = io.open(MAIN, encoding="utf-8").read()

reps = [
    # 1) GRF 峰值低估的 8%/13% 与比值不符（直比为 9.4%/14.0%）：同时给出比值，消除歧义
    ("the estimated mean peak vertical GRF underestimated the measured peak by approximately 8\\% in AB06 (847.5 versus 934.9~N) and 13\\% in AB07 (623.2 versus 725.0~N),",
     "the estimated mean peak vertical GRF underestimated the measured peak by approximately 9\\% in AB06 (847.5 versus 934.9~N; mean per-trial peak ratio 0.92) and 14\\% in AB07 (623.2 versus 725.0~N; ratio 0.87),"),
    # 2) 同一口径在讨论中再次出现
    ("The template reproduces the peak force to within 8\\%",
     "The template reproduces the peak force to within about 9\\%"),
    # 3) 41% 不是"dominates"
    ("What the coefficients describe is a fixed affine distortion whose bias dominates:",
     "What the coefficients describe is a fixed affine distortion:"),
]
for old, new in reps:
    c = t.count(old)
    print(c, old[:60])
    assert c == 1
    t = t.replace(old, new)
io.open(MAIN, "w", encoding="utf-8", newline="\n").write(t)

c = io.open(COVER, encoding="utf-8").read()
reps2 = [
    ("        0.2\\% and recovers pooled RMSE to 21.78~N$\\cdot$m, better than the\n"
     "        deployed correction (24.53~N$\\cdot$m). The accuracy that was\n"
     "        attributed to machine learning is the accuracy of a recalibration.",
     "        0.2\\% and recovers pooled RMSE to 21.78~N$\\cdot$m, better than the\n"
     "        deployed correction (24.53~N$\\cdot$m). The accuracy that was\n"
     "        attributed to machine learning is the accuracy of a recalibration.\n"
     "        The calibrated output is, however, no better than a constant\n"
     "        predictor (21.75~N$\\cdot$m): the scalar removes the bias without\n"
     "        recovering the waveform, so calibration is necessary but not\n"
     "        sufficient."),
    ("The manuscript fits the Biomechanics and Rehabilitation Engineering sections.",
     "The manuscript fits the Musculoskeletal, Movement and Assistive Biomechanics section."),
]
for old, new in reps2:
    cc = c.count(old)
    print(cc, old[:60])
    assert cc == 1
    c = c.replace(old, new)
io.open(COVER, "w", encoding="utf-8", newline="\n").write(c)
print("done")
