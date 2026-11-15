# -*- coding: utf-8 -*-
"""apply_v4_framing.py — P0-1（标定≈常数）、P0-2（增益/偏置口径）、P1（标题/注/假设）

所有操作带断言：任一匹配失败则整体不写回。
"""
import io
import re

MF = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
MAIN = MF + r"\main.tex"
SUPP = MF + r"\supplementary\supplementary.tex"
COVER = MF + r"\cover_letter.tex"

NEW_TITLE = ("Missing Load Information Does Not Explain the Amplitude Error of "
             "Electromyography-Free Knee Moment Estimation: A Single-Subject "
             "Substitution Experiment with Seven-Subject Replication")

t = io.open(MAIN, encoding="utf-8").read()
orig = t


def sub_flex(old, new, n=1):
    """按空白弹性匹配（跨行）的整句替换。"""
    global t
    pat = re.escape(old).replace(r"\ ", r"\s+")
    c = len(re.findall(pat, t, flags=re.S))
    assert c == n, f"flex count {c} != {n}: {old[:70]!r}"
    t = re.sub(pat, lambda _: new, t, flags=re.S)


def sub_re(pattern, new, n=1):
    global t
    c = len(re.findall(pattern, t, flags=re.S))
    assert c == n, f"regex count {c} != {n}: {pattern[:60]!r}"
    t = re.sub(pattern, lambda _: new, t, flags=re.S)


def replace_line(prefix, new):
    global t
    lines = t.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    assert len(idx) == 1, (prefix[:40], len(idx))
    lines[idx[0]] = new
    t = "\n".join(lines)


# 标题
sub_re(r"\\title\{Missing Load Information Does Not Explain the Amplitude Error of\s+"
       r"Electromyography-Free Knee Moment Estimation: A Seven-Subject Substitution\s+"
       r"and Calibration Analysis\}",
       "\\title{" + NEW_TITLE + "}")

# 摘要
replace_line("Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate ligament rec",
             "Knee strength assessment after total knee arthroplasty (TKA) and anterior cruciate "
             "ligament reconstruction (ACLR) usually requires laboratory equipment, and knee moments "
             "derived from kinematics alone are mechanically indeterminate; the usual explanation for "
             "the amplitude error is that the load is not measured.")

replace_line("We asked whether an electromyography-free Hill-type pipeline",
             "We asked whether an electromyography-free Hill-type pipeline preserves input fidelity, "
             "recovers agreement with inverse dynamics after residual correction, transfers to new "
             "subjects, and owes its amplitude error to the missing load.")

replace_line("Kinematic processing preserved input fidelity (knee root-mean-square error",
             "Kinematic processing preserved input fidelity (knee root-mean-square error, "
             "RMSE,~=~0.082$^{\\circ}$). The uncorrected physical model overestimated the peak knee "
             "extension moment by 87\\% (142.3 versus 75.9~N$\\cdot$m), and 41\\% of its mean squared "
             "error was a constant offset (+32.9~N$\\cdot$m). Substituting the measured GRF raised "
             "per-trial RMSE from 53.22 to 57.12~N$\\cdot$m (70/97 trials worse, $p$~$<$~0.001) and "
             "left the peak error at 85\\%. The learned correction lowered pooled RMSE to "
             "24.53~N$\\cdot$m but collapsed to a two-parameter rescaling (21.96 versus "
             "22.00~N$\\cdot$m, 0.2\\%) without improving within-trial agreement (intraclass "
             "correlation coefficient, ICC(2,1),~=~0.144). Retrained across six subjects it improved "
             "pooled RMSE, ICC(2,1) and $r$ in 7/7 folds, yet beat a training-set constant predictor "
             "in only 3/7. One scalar fitted on the session's other trials reached 21.78~N$\\cdot$m, "
             "but the calibrated output was nearly constant (SD 3.40~N$\\cdot$m) and no better than "
             "a constant predictor (21.75~N$\\cdot$m).")

replace_line("The amplitude error is a fixed gain in the transfer",
             "The amplitude error is a fixed affine distortion of the model's own output, not "
             "missing load information, and a scalar removes its bias; because the calibrated output "
             "carries no waveform information, calibration is necessary but not sufficient. With a "
             "minimal detectable change of 20.4~N$\\cdot$m (26.9\\% of the trial-peak moment), 2.7 "
             "times the 10\\% limb-symmetry margin used for return-to-sport decisions, the "
             "configuration, tested in seven healthy adults walking, supports screening only.")

# MDC 假设
sub_flex("Establishing whether it can track deficits of that size, rather than only larger ones, requires the dynamometry comparison identified in the Future Directions discussion.",
         "This treats between-trial variability within one session as a proxy for between-session "
         "repeatability, which is optimistic. Establishing whether it can track deficits of that "
         "size, rather than only larger ones, requires the dynamometry comparison identified in the "
         "Future Directions discussion.")

# 3.8 消融
sub_re(r"The correction is thus a global rescaling of the physical model's output by a factor of\s+"
       r"roughly \$1/12\.6\$, plus a constant offset\.",
       "The correction is thus a global rescaling of the physical model's output by a factor of "
       "roughly 1/12.6, plus a constant offset. That slope should not be read as a physical gain: "
       "with a correlation of only 0.085 it is attenuated by the mismatch between the two "
       "waveforms, and a direct fit on the engine's torque series gives 0.052 "
       "(Section~\\ref{sec:calibration}). What the coefficients describe is a fixed affine "
       "distortion whose bias dominates: the uncorrected output has a mean of $+$38.0~N$\\cdot$m "
       "against a reference mean of $+$5.1~N$\\cdot$m, so $+$32.9~N$\\cdot$m, or 41\\% of the mean "
       "squared error, is a constant offset.")

# 消融表注
sub_flex("The constant-predictor row uses the reference mean as its estimate and contains no waveform information.",
         "The constant-predictor row uses the mean reference moment of the held-out set as its "
         "estimate and contains no waveform information; it is an oracle baseline that is "
         "unavailable in deployment, and the deployable training-set constant is used in "
         "Section~\\ref{sec:loso}.")

# 3.9 标定
sub_re(r"Amplitude error is therefore one session-level\s+parameter.*?Two limits\s+apply\.",
       "The amplitude error is therefore one session-level parameter, not a state-dependent "
       "surface. What the scalar changes, however, is the bias and not the information. After the "
       "scale-only fit the output has a standard deviation of 3.40~N$\\cdot$m against a reference "
       "standard deviation of 21.75~N$\\cdot$m, its correlation with the reference remains 0.085, "
       "and its pooled RMSE (21.78~N$\\cdot$m) is indistinguishable from that of a constant "
       "predictor (21.75~N$\\cdot$m): the calibrated model explains less than 1\\% of the variance "
       "of the reference moment. Amplitude calibration is therefore necessary but not sufficient; "
       "it removes the bias and leaves the waveform untouched. Two limits apply.")

# 讨论主结果
sub_flex("recovers pooled RMSE to 21.78~N$\\cdot$m (Section~\\ref{sec:calibration}), whereas",
         "recovers pooled RMSE to 21.78~N$\\cdot$m (Section~\\ref{sec:calibration}) while leaving "
         "the output nearly constant (SD 3.40~N$\\cdot$m, no better than a constant predictor), "
         "whereas")

# 机制：两倍是 RMS 比
sub_flex("the term that converts force into moment overestimates by a factor of about two",
         "the load-to-moment term has about twice the RMS of the reference")

# 结论第二段
sub_flex("Amplitude is a single session-level parameter that a scalar calibration absorbs; waveform agreement remains poor",
         "Amplitude is a single session-level parameter that a scalar calibration removes, but the "
         "calibrated output is nearly constant (SD 3.40~N$\\cdot$m) and no better than a constant "
         "predictor, so calibration is necessary but not sufficient. Waveform agreement remains poor")

assert t != orig
io.open(MAIN, "w", encoding="utf-8", newline="\n").write(t)
print("main.tex updated")

# ── supplementary ──────────────────────────────────────────────────────────
s = io.open(SUPP, encoding="utf-8").read()
so = s
s2 = re.sub(r"Missing Load Information Does Not Explain the Amplitude Error of\s+"
            r"Electromyography-Free Knee Moment Estimation: A Seven-Subject Substitution\s+"
            r"and Calibration Analysis",
            NEW_TITLE, s, flags=re.S)
assert s2 != s, "supp title"
s = s2
pat = re.escape("A single scalar therefore matches a 358-trial, 15-feature training procedure and "
                "exceeds the accuracy of the correction that was actually deployed.").replace(r"\ ", r"\s+")
assert len(re.findall(pat, s, flags=re.S)) == 1, "supp sentence"
s = re.sub(pat, lambda _: (
    "A single scalar therefore matches a 358-trial, 15-feature training procedure on RMSE and "
    "exceeds the deployed correction. It does so by removing the bias, not by adding information: "
    "the scale-only output has a standard deviation of 3.40~N$\\cdot$m against a reference standard "
    "deviation of 21.75~N$\\cdot$m, its correlation with the reference is unchanged at 0.085, and "
    "its pooled RMSE (21.78~N$\\cdot$m) is indistinguishable from that of a constant predictor "
    "(21.75~N$\\cdot$m)."), s, flags=re.S)
io.open(SUPP, "w", encoding="utf-8", newline="\n").write(s)
print("supplementary updated")

# ── cover letter ───────────────────────────────────────────────────────────
c = io.open(COVER, encoding="utf-8").read()
c2 = re.sub(r"Missing Load Information Does Not Explain the Amplitude Error of\s+"
            r"Electromyography-Free Knee Moment Estimation: A Seven-Subject Substitution\s+"
            r"and Calibration Analysis",
            NEW_TITLE, c, flags=re.S)
assert c2 != c, "cover title"
io.open(COVER, "w", encoding="utf-8", newline="\n").write(c2)
print("cover_letter updated")
