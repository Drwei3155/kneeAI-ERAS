#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compare_png_pairs.py — 比较重导出前后 PNG 的尺寸与逐像素差异。"""
import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

FIG = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\figures")
STEMS = ["fig1_pipeline", "fig1_tier1_kinematic", "fig2_torque_timeseries",
         "fig3_scatter", "fig4_bland_altman", "fig5_distributions",
         "fig6_tier3_normative", "fig7_cross_trial", "fig8_seven_subject_summary"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


print("%-28s %-14s %-14s %-8s %s" % ("stem", "old size", "new size", "identical", "pixel diff"))
for s in STEMS:
    new = FIG / ("%s.png" % s)
    old = FIG / ("%s.png.bak_before_fonttype42" % s)
    a = Image.open(old).convert("RGB")
    b = Image.open(new).convert("RGB")
    same_size = a.size == b.size
    if same_size:
        d = np.asarray(ImageChops.difference(a, b))
        changed = int(np.count_nonzero(d.any(axis=2)))
        frac = changed / float(a.size[0] * a.size[1])
        maxdiff = int(d.max())
        pix = "size=%s changed_px=%d (%.4f%%) maxdiff=%d" % (a.size, changed, 100 * frac, maxdiff)
    else:
        pix = "SIZE MISMATCH old=%s new=%s" % (a.size, b.size)
    print("%-28s %-14s %-14s %-8s %s" % (
        s, "%s/%dB" % (a.size, old.stat().st_size),
        "%s/%dB" % (b.size, new.stat().st_size),
        sha(old) == sha(new), pix))
