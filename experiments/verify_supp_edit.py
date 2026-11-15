#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_supp_edit.py — 用字节数守恒核对 supplementary.tex 只做了目标替换。"""
from pathlib import Path

P = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex")
t = P.read_text(encoding="utf-8")

OLD = "within the 40--90~N$\\cdot$m range expected for level-ground\nwalking in a 74.8~kg adult"
NEW = ("consistent with the magnitude of the knee extension moment in\n"
       "level walking")

raw = P.read_bytes()
print("current bytes: %d" % len(raw))
print("non-ascii chars: %d" % sum(1 for ch in t if ord(ch) > 127))
print("delta from replacement (chars): %+d" % (len(NEW) - len(OLD)))
print("=> expected previous bytes: %d" % (len(raw) - (len(NEW) - len(OLD))))
print("recorded pre-edit size from directory listing: 27304")
print("40--90 remaining: %d" % t.count("40--90"))
print("old phrase remaining: %d" % t.count("range expected for level-ground"))
print("new phrase present: %d" % t.count(NEW))
i = t.find("physiologically plausible")
print("---- context ----")
print(t[i - 60:i + 300])
