# -*- coding: utf-8 -*-
"""Final compression pass: Introduction, Conclusion, back matter, and the abstract."""
import re
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
t = MAIN.read_text(encoding="utf-8")
shutil.copy2(MAIN, MF / "main.tex.bak_before_trackB3")


def flex(s):
    return re.compile(r"\s+".join(re.escape(w) for w in s.split()))


EDITS = [
    # ---- Introduction: drop the unverified 2005 baseline (also removes a C4 item)
    ("projected to grow by 673\\%, from 450,000 procedures in 2005 to 3.48 million by 2030",
     "projected to grow by 673\\% to 3.48 million procedures by 2030",
     "intro: 2005 baseline removed"),

    # ---- Introduction: gold-standard paragraph, two redundant clauses
    ("confining it to specialised rehabilitation centres and research laboratories "
     "\\citep{drouin2004reliability}",
     "confining it to specialised centres and research laboratories \\citep{drouin2004reliability}",
     "intro: dynamometry clause"),
    ("These resource-intensive requirements create a gap in community and primary-care settings, "
     "where most postoperative rehabilitation occurs. Given the resource demands of laboratory-grade "
     "dynamometry, there is an unmet need",
     "These requirements create a gap in community and primary-care settings, where most "
     "postoperative rehabilitation occurs. There is therefore an unmet need",
     "intro: gap paragraph"),

    # ---- Introduction: duplicated "what remains unquantified" framing
    (" Recent markerless systems reach useful accuracy by supplying that information through "
     "physics-based simulation and laboratory-trained priors rather than by removing the need for "
     "it \\citep{uhlrich2023opencap, gilon2026opencapmonocular}. What remains unquantified is where "
     "the resulting boundary lies for a formulation that deliberately omits both sources, and what "
     "a learned correction can and cannot do about it. Characterising that boundary matters because "
     "it determines what such pipelines can and cannot be used for, and because it identifies which "
     "component limits accuracy.",
     " Recent markerless systems reach useful accuracy by supplying that information through "
     "physics-based simulation and laboratory-trained priors rather than by removing the need for "
     "it \\citep{uhlrich2023opencap, gilon2026opencapmonocular}. Where the boundary lies for a "
     "formulation that deliberately omits both sources, and what a learned correction can and "
     "cannot do about it, remains unquantified; characterising it identifies which component limits "
     "accuracy.",
     "intro: duplicated framing"),

    # ---- Introduction: hypotheses paragraph
    ("These are stated as capability claims because that is how such pipelines are ordinarily "
     "evaluated; the contribution of this work, however, is not the confirmation of any of them but "
     "the mechanistic explanation of why the second and third fail and the resulting quantitative "
     "boundary.",
     "The contribution of this work is not the confirmation of these claims but the mechanistic "
     "explanation of why the second and third fail, and the resulting quantitative boundary.",
     "intro: hypotheses framing"),

    # ---- Abstract: the constant-predictor point belongs in the body, not the abstract
    (" Pooled RMSE is thus unreliable here, a constant predictor carrying no waveform information "
     "having scored lower than every fitted model (21.75~N$\\cdot$m). Minimal detectable change was "
     "20.4~N$\\cdot$m.",
     " Minimal detectable change was 20.4~N$\\cdot$m.",
     "abstract: constant-predictor clause"),

    # ---- Conclusion: restated Results numbers that the reader has just read
    ("We characterised the accuracy and failure modes of a lightweight, EMG-free Hill-type pipeline "
     "for knee joint moment estimation from kinematic input. Kinematic processing preserved input "
     "fidelity (ICC~$\\approx$~1.000, RMSE~$<$~0.3$^{\\circ}$). Neither the moment waveform nor its "
     "amplitude was recovered. Within-trial agreement was poor in both subjects (ICC(2,1) = 0.144 "
     "and 0.055); the uncorrected physical model overestimated peak moments by 87\\% and 36\\%, and "
     "residual correction turned the first of these into a 26.4\\% underestimation while compressing "
     "dynamic range ($r$ decreased from 0.283 to 0.226). A feature ablation established what the "
     "correction actually does: it reduces to a single affine rescaling of the physical model's "
     "output (a factor of approximately 0.079 plus a constant), which a two-parameter linear model "
     "matches to within 0.2\\%, while the physical backbone itself contributes a real and measurable "
     "21.0\\% of the RMSE reduction.",
     "We characterised the accuracy and failure modes of a lightweight, EMG-free Hill-type pipeline "
     "for knee joint moment estimation from kinematic input. Kinematic processing preserved input "
     "fidelity, but neither the moment waveform nor its amplitude was recovered: within-trial "
     "agreement was poor in both subjects, and residual correction compressed dynamic range rather "
     "than restoring waveform agreement. A feature ablation established what the correction actually "
     "does: it reduces to a single affine rescaling of the physical model's output, which a "
     "two-parameter linear model matches to within 0.2\\%, while the physical backbone itself "
     "contributes a real and measurable 21.0\\% of the RMSE reduction.",
     "conclusion: restated numbers"),

    # ---- Conclusion: limitations paragraph
    ("The present work is limited in two further ways. First, no video or markerless data were used: "
     "all kinematic input was marker-based, so the results are conditional on accurate kinematics "
     "and do not characterise performance under pose-estimation error. Second, the assessment was "
     "confined to two healthy subjects and to level-ground walking.",
     "Two further limitations apply. No video or markerless data were used: all kinematic input was "
     "marker-based, so the results are conditional on accurate kinematics and do not characterise "
     "performance under pose-estimation error. The assessment was also confined to two healthy "
     "subjects and to level-ground walking.",
     "conclusion: limitations"),

    # ---- Back matter: trim the two provenance caveats
    ("We subsequently re-verified both subjects' anthropometrics against the source headers, where "
     "they matched the values used here; two header fields are unreliable (an identical "
     "\\texttt{age\\_years} of 20 for both subjects, and \\texttt{male} recorded for AB07 although "
     "the subject is female), but neither enters any analysis.",
     "We subsequently re-verified both subjects' anthropometrics against the source headers, where "
     "they matched the values used here; two header fields are unreliable (an identical "
     "\\texttt{age\\_years} of 20 for both subjects, and \\texttt{male} recorded for AB07), but "
     "neither enters any analysis.",
     "back matter: provenance"),
]

print("=" * 96)
print("TRACK B (pass 3)")
print("=" * 96)
total = 0
for old, new, label in EDITS:
    hits = list(flex(old).finditer(t))
    if len(hits) != 1:
        print("  [SKIP] %-34s matched %d times" % (label, len(hits)))
        continue
    delta = len(new.split()) - len(old.split())
    total += delta
    t = t[:hits[0].start()] + new + t[hits[0].end():]
    print("  [ OK ] %-34s %+5d words" % (label, delta))

MAIN.write_text(t, encoding="utf-8")
print("-" * 96)
print("  total %+d source words" % total)
