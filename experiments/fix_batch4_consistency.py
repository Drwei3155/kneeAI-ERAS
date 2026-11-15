# -*- coding: utf-8 -*-
"""
第 4 批：修掉与新 LOSO 结论冲突的残留措辞 + 补充材料旧标题 + 封面信旧结论。

核心原则：把"校正不可迁移"改成"单受试者训练的校正不可迁移振幅；多受试者训练可迁移波形但不迁移振幅"。
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN, SUP, COV = MF / "main.tex", MF / "supplementary" / "supplementary.tex", MF / "cover_letter.tex"

# ---------------- main.tex ----------------
shutil.copy2(MAIN, MAIN.with_suffix(".tex.bak_before_consistency"))
t = MAIN.read_text(encoding="utf-8")

MAIN_EDITS = [
    # 引言：why the second and third fail
    ("The contribution of this work is not the confirmation of these claims but the mechanistic "
     "explanation of why the second and third fail, and the resulting quantitative boundary.",
     "The contribution of this work is not the confirmation of these claims but a quantitative "
     "account of where the second and third break down, and of the resulting operating boundary.",
     "引言：fail 措辞"),

    # 讨论：did not generalise
    ("Second, the subject-specific correction did not generalise: applied to AB07 without retraining",
     "Second, a correction trained on a single subject did not generalise to another: applied to AB07 "
     "without retraining",
     "讨论：single-subject 限定"),

    # 讨论：explains why the correction fails to transfer
    ("The same mechanism explains why the correction fails to transfer. A rescaling factor is a "
     "global property of the subject and recording session on which it was fitted, not a function of "
     "the instantaneous gait state, so it carries no information that could adjust to a new individual.",
     "The same mechanism explains why a single-subject correction cannot transfer its amplitude "
     "calibration. A rescaling factor is a global property of the subject and recording session on "
     "which it was fitted, not a function of the instantaneous gait state, so it carries no "
     "information that could adjust to a new individual; training on several subjects transfers "
     "waveform structure but leaves that amplitude scale uncalibrated.",
     "讨论：fails to transfer"),
]

print("=" * 84)
print("main.tex")
print("=" * 84)
for old, new, lab in MAIN_EDITS:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-30s found %d" % (lab, n)); continue
    t = t.replace(old, new); print("  [ OK ] %s" % lab)
MAIN.write_text(t, encoding="utf-8")

# ---------------- supplementary 标题 ----------------
shutil.copy2(SUP, SUP.with_suffix(".tex.bak_before_consistency"))
s = SUP.read_text(encoding="utf-8")
OLD_T = ("Operating Boundaries of EMG-Free Knee Moment Estimation from Joint Kinematics:\n"
         "A Mechanistic Analysis of Why Residual Correction Fails to Transfer}")
NEW_T = ("Operating Boundaries of Electromyography-Free Knee Moment Estimation from Joint Kinematics:\n"
         "Residual Correction Transfers Waveform Structure but Not Absolute Amplitude Calibration}")
print()
print("=" * 84)
print("supplementary.tex 标题")
print("=" * 84)
if s.count(OLD_T) == 1:
    s = s.replace(OLD_T, NEW_T, 1); SUP.write_text(s, encoding="utf-8")
    print("  [ OK ] 标题已同步")
else:
    print("  [SKIP] 未唯一匹配:", s.count(OLD_T))

# ---------------- cover letter 正文 ----------------
shutil.copy2(COV, COV.with_suffix(".tex.bak_before_consistency"))
c = COV.read_text(encoding="utf-8")
COV_EDITS = [
    (r"  \item \textbf{Neither the waveform nor its amplitude transfers.} Within-trial",
     r"  \item \textbf{A single-subject correction transfers bias but not waveform.} Within-trial",
     "封面信 bullet1 标题"),
    (r"        agreement in only four and frame-level correlation in only four: this is",
     r"        agreement in only four and frame-level correlation in only four: this is",
     "占位"),
    (r"  \item \textbf{The learned correction does not transfer across subjects.} Applied",
     r"  \item \textbf{Retrained across subjects, it transfers waveform but not amplitude.} Applied",
     "封面信 bullet2 标题"),
]
print()
print("=" * 84)
print("cover_letter.tex")
print("=" * 84)
for old, new, lab in COV_EDITS:
    if lab == "占位":
        continue
    n = c.count(old)
    if n != 1:
        print("  [SKIP] %-26s found %d" % (lab, n)); continue
    c = c.replace(old, new); print("  [ OK ] %s" % lab)
COV.write_text(c, encoding="utf-8")

# ---------------- 复核 ----------------
print("\n--- 复核残留 ---")
for f, pats in ((MAIN, ["fails to transfer", "did not generalise", "second and third fail"]),
                (SUP, ["Fails to Transfer", "EMG-Free"]),
                (COV, ["Neither the waveform", "does not transfer across"])):
    txt = f.read_text(encoding="utf-8")
    for p in pats:
        print("  %-22s %-24s %d" % (f.name, p, txt.count(p)))
