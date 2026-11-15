#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compare_tiff_pairs.py — 比较重导出前后 TIFF 的尺寸与逐像素差异。"""
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

FIG = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\figures")
STEMS = ["fig1_pipeline", "fig1_tier1_kinematic", "fig2_torque_timeseries",
         "fig3_scatter", "fig4_bland_altman", "fig5_distributions",
         "fig6_tier3_normative", "fig7_cross_trial", "fig8_seven_subject_summary"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


print("%-28s %-20s %-20s %-8s %s" % ("stem", "old", "new", "bytes==", "pixel diff"))
for s in STEMS:
    new = FIG / ("%s.tiff" % s)
    old = FIG / ("%s.tiff.bak_before_fonttype42" % s)
    a = Image.open(old).convert("RGB")
    b = Image.open(new).convert("RGB")
    if a.size == b.size:
        d = np.asarray(ImageChops.difference(a, b))
        changed = int(np.count_nonzero(d.any(axis=2)))
        pix = "size=%s changed_px=%d (%.4f%%) maxdiff=%d" % (
            a.size, changed, 100.0 * changed / (a.size[0] * a.size[1]), int(d.max()))
    else:
        pix = "SIZE MISMATCH old=%s new=%s" % (a.size, b.size)
    print("%-28s %-20s %-20s %-8s %s" % (
        s, "%s/%dB" % (a.size, old.stat().st_size),
        "%s/%dB" % (b.size, new.stat().st_size),
        sha(old) == sha(new), pix))
