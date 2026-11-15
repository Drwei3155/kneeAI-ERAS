# -*- coding: utf-8 -*-
"""
Restore word-count headroom by removing duplication inside section 3.2.

The same statistics (ICC 0.107/0.144, r 0.226/0.283, +87%/+36%) are restated in
four separate paragraphs of this subsection. Each restatement is removed once and
the number kept where it is first established, so nothing is lost.
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_tier2_dedup")

EDITS = [
    # 1. opening: compress the two-level explanation
    ("Torque agreement is reported at two levels, both using the standard ICC(2,1) "
     "(Section~\\ref{sec:stats}; see Supplementary Section~S6 for the retired variance-ratio "
     "index). \\textit{Within-trial agreement} is the mean across the 97 trials of the ICC(2,1) "
     "computed on each trial's frame series, and quantifies how closely the estimated and "
     "reference waveforms agree within a trial. \\textit{Pooled frame-level agreement} is "
     "quantified by RMSE, Pearson~$r$, and Bland--Altman analysis across all 49,002 frames, and "
     "captures amplitude accuracy. The two levels can dissociate, so we report both and do not "
     "treat either as sufficient on its own.",
     "Torque agreement is reported at two levels, both using the standard ICC(2,1) "
     "(Section~\\ref{sec:stats}; see Supplementary Section~S6). \\textit{Within-trial agreement} "
     "is the mean across the 97 trials of the per-trial ICC(2,1), quantifying waveform agreement "
     "within a trial; \\textit{pooled frame-level agreement} is quantified by RMSE, Pearson~$r$ "
     "and Bland--Altman analysis across all 49,002 frames, capturing amplitude accuracy. The two "
     "can dissociate, so we report both and treat neither as sufficient on its own.",
     "opening two-level explanation"),

    # 2. drop the derived r^2 restatement
    ("Both levels of agreement were therefore low: the within-trial ICC(2,1) falls in the "
     "``poor'' band, and the frame-level $r$ accounts for only 5.1\\% of variance.",
     "Both levels of agreement were therefore low: the within-trial ICC(2,1) falls in the "
     "``poor'' band.",
     "derived r-squared restatement"),

    # 3. tighten the Fourth point
    ("Fourth, the mean absolute per-trial Bland--Altman bias was 13.93~$\\pm$~8.12~N$\\cdot$m, "
     "against a pooled frame-level bias of $+$1.82~N$\\cdot$m; the two quantify different "
     "quantities (Section~\\ref{sec:stats}).",
     "Fourth, the mean absolute per-trial Bland--Altman bias (13.93~$\\pm$~8.12~N$\\cdot$m) and "
     "the pooled frame-level bias ($+$1.82~N$\\cdot$m) quantify different quantities "
     "(Section~\\ref{sec:stats}).",
     "Fourth point"),

    # 4. generalisation gap: the ICC/r values are already established above
    ("The within-trial ICC(2,1) moved from 0.107 (uncorrected) to 0.144 (corrected), while the "
     "frame-level $r$ fell from 0.283 to 0.226; neither condition achieved agreement that would "
     "be described as more than poor, so the correction improved average error without "
     "recovering the waveform.",
     "Neither condition achieved more than poor agreement, so the correction improved average "
     "error without recovering the waveform.",
     "generalisation-gap restatement"),

    # 5. AB07 paragraph: drop the repeated AB06 comparison and repeated peak percentages
    ("Both subjects showed low within-trial agreement (ICC(2,1) = 0.055 for AB07 vs.\\ 0.107 for "
     "AB06), and AB07's frame-level correlation, with an interval that includes zero, cannot be "
     "distinguished from chance. Neither the waveform nor its amplitude is therefore reproduced "
     "for AB07, and the two subjects differ principally in the magnitude of the systematic "
     "overestimation. The mean peak knee extension moment estimated by the physical model was "
     "142.3~N$\\cdot$m for AB06 (without GBM) vs.\\ 75.9~N$\\cdot$m ground truth (+87\\%) and "
     "85.6~N$\\cdot$m for AB07 vs.\\ 62.8~N$\\cdot$m ground truth (+36\\%); the physical model "
     "therefore overestimates peak moments for both subjects, with a subject-specific degree of "
     "overestimation. These differing overestimation magnitudes confirm that the generic "
     "Hill-type model, without per-subject calibration, cannot correctly scale the moment "
     "magnitude across individuals.",
     "AB07's frame-level correlation, with an interval that includes zero, cannot be "
     "distinguished from chance. Neither the waveform nor its amplitude is therefore reproduced "
     "for AB07. Its peak knee extension moment was estimated at 85.6~N$\\cdot$m against "
     "62.8~N$\\cdot$m ground truth, confirming that a generic Hill-type model without "
     "per-subject calibration cannot scale moment magnitude across individuals.",
     "AB07 paragraph duplication"),
]

print("=" * 96)
print("3.2 DEDUPLICATION")
print("=" * 96)
total = 0
for old, new, label in EDITS:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-38s found %d" % (label, n))
        continue
    d = len(new.split()) - len(old.split())
    total += d
    t = t.replace(old, new)
    print("  [ OK ] %-38s %+4d words" % (label, d))

MAIN.write_text(t, encoding="utf-8")
print("-" * 96)
print("  net %+d source words" % total)
