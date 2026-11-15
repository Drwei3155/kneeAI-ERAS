# -*- coding: utf-8 -*-
"""batchB_ab07_bade.py — AB07 溯源修正 + Bade 80% 保守处理"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

reps = [
    # 1) Methods: 去掉未获数据支持的 female
    ("A second subject, AB07 (female, 55~kg, 1.65~m, BMI 20.2~kg/m$^{2}$)",
     "A second subject, AB07 (55~kg, 1.65~m, BMI 20.2~kg/m$^{2}$)"),
    # 2) Table 2 caption
    ("AB07 results from subject AB07 (female, 55~kg, 1.65~m, physical model only without GBM correction)",
     "AB07 results from subject AB07 (55~kg, 1.65~m, physical model only without GBM correction)"),
    # 3) Results AB07 paragraph
    ("On the second subject AB07 (female, 55~kg, 1.65~m, physical model only without GBM correction)",
     "On the second subject AB07 (55~kg, 1.65~m, physical model only without GBM correction)"),
    # 4) Bade 80.0% 保守处理（PMC 全文未直接报告 80.0%；Table 2 约 84.6%）
    ("then recovers to 80.0\\% of preoperative at 3~months and returns to preoperative levels by 6~months",
     "then approaches preoperative levels by 3~months and returns to them by 6~months"),
    # 5) 溯源段落：按 b3d header 实测值改写（不再声称 \"re-verified ... matched\"）
    ("Both subjects' anthropometrics were re-verified against the source headers and matched the values used here; "
     "two header fields are unreliable (an identical \\texttt{age\\_years} of 20 for both subjects, and \\texttt{male} recorded for AB07), but neither enters any analysis.",
     "The \\texttt{b3d} header records AB06 as male, 74.8~kg and 1.80~m, matching the values used. "
     "For AB07 it records 55.3~kg and 1.65~m; the analysis used 55~kg, and this 0.3~kg difference changes pooled RMSE by 0.16~N$\\cdot$m and the peak estimate by 0.5~N$\\cdot$m. "
     "The header's sex field is \\texttt{male} for both subjects and its \\texttt{age\\_years} is 20 for both; the AB07 analysis configuration used female, but using the header's male value left every AB07 metric unchanged, and using age 20 instead of 28 left every AB06 metric unchanged, so neither field affects the reported results (Supplementary Section~S3)."),
]
for old, new in reps:
    c = t.count(old)
    print(c, "|", old[:70].replace("\n", " "))
    assert c == 1, old[:90]
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("main.tex updated")
