# -*- coding: utf-8 -*-
"""
Disclose how the two subjects were selected, truthfully.

The user's account: AB06 and AB07 were picked randomly / arbitrarily; data for
the remaining subjects were never downloaded. So the honest statement is NOT
"these were the only subjects that met the criteria" (that would be fabrication),
and NOT "randomly selected" either (no formal randomisation procedure is
described, and claiming one invites a methods challenge).

What is both true and defensible: the subjects were NOT pre-screened on gait
characteristics, model fit, or outcome. That pre-empts the "you cherry-picked
favourable subjects" objection without overclaiming a sampling design.

A ~30-word trim in section 4.2 (which restates Result numbers already given in
Figure 7 and section 3.7) offsets the addition, keeping the word budget flat.
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_subject_selection")

EDITS = [
    # 1. Methods: state the selection honestly
    ("Subject AB06 (male, 74.8~kg, 1.80~m, healthy adult, body mass index (BMI) "
     "23.1~kg/m$^{2}$) served as the primary assessment case.",
     "Subject AB06 (male, 74.8~kg, 1.80~m, healthy adult, body mass index (BMI) "
     "23.1~kg/m$^{2}$) served as the primary assessment case. Neither subject (AB06, AB07) "
     "was screened on gait characteristics, model fit, or outcome: both were taken as they "
     "appeared in the release, and only these two were downloaded, so the sample is arbitrary "
     "rather than representative.",
     "Methods: subject-selection disclosure"),

    # 2. section 4.2: compress the between-trial restatement
    ("Direct between-trial analyses (Figure~\\ref{fig:fig7_cross}) showed that the trial-mean "
     "moment across all frames exhibited no meaningful correlation with the reference "
     "($r = -0.23$), whereas the trial-mean extensor moment and the trial-peak moment showed "
     "modest positive correlations ($r = 0.383$ and $0.344$ respectively, both $p$~$<$~0.001; "
     "ICC(2,1) = 0.304 and 0.247), the latter with a large trial-level negative bias of "
     "$-$20.0~N$\\cdot$m. The pipeline can therefore discriminate coarsely between trials of "
     "distinctly different moment magnitude, but should not be used to rank trials within a "
     "homogeneous walking session.",
     "Direct between-trial analyses (Figure~\\ref{fig:fig7_cross}) showed no meaningful "
     "correlation for the trial-mean moment across all frames ($r = -0.23$) but modest positive "
     "correlations for the trial-mean extensor and trial-peak moments ($r = 0.383$ and $0.344$, "
     "both $p$~$<$~0.001), so the pipeline can discriminate coarsely between trials of "
     "distinctly different magnitude but should not be used to rank trials within a homogeneous "
     "walking session.",
     "4.2: compress between-trial restatement"),

    # 3. same paragraph: tighten the opening clause
    ("The within-trial ICC(2,1) of 0.144 should not be read as a between-trial reliability: it "
     "is computed within each trial and is insensitive to trial-to-trial magnitude differences.",
     "The within-trial ICC(2,1) of 0.144 is not a between-trial reliability: it is computed "
     "within each trial and is insensitive to trial-to-trial magnitude differences.",
     "4.2: tighten opening clause"),
]

print("=" * 96)
print("SUBJECT-SELECTION DISCLOSURE")
print("=" * 96)
total = 0
for old, new, label in EDITS:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-42s found %d" % (label, n))
        continue
    d = len(new.split()) - len(old.split())
    total += d
    t = t.replace(old, new)
    print("  [ OK ] %-42s %+4d words" % (label, d))

MAIN.write_text(t, encoding="utf-8")
print("-" * 96)
print("  net %+d source words" % total)
