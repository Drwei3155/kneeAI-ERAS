# -*- coding: utf-8 -*-
"""final_wording_v4.py — 两处措辞收尾"""
import io

MAIN = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(MAIN, encoding="utf-8").read()

reps = [
    ("the configuration, tested in seven healthy adults walking, supports screening only.",
     "the configuration, tested in seven healthy adults walking, supports population-level "
     "screening only."),
    ("Amplitude and waveform therefore fail for different reasons and require different remedies.",
     "Amplitude and waveform therefore fail for different reasons."),
]
for o, n in reps:
    c = t.count(o)
    print(c, o[:50])
    assert c == 1
    t = t.replace(o, n)

io.open(MAIN, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
