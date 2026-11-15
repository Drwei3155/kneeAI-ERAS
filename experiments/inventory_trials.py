# -*- coding: utf-8 -*-
"""inventory_trials.py — 逐受试者/逐 split 统计 trial 与筛选后数量"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
RUN = PROJECT / "experiments" / "results" / "run_addbiomech"
B3D = Path(r"E:\muscle\ke9.0\open source data")
sys.path.insert(0, str(PROJECT / "experiments"))
from read_b3d_frames import B3D as B3DReader  # noqa: E402

print("%-6s %-12s %8s %8s %8s %10s" % ("subj", "split", "b3d_tr", "csv_tr", "kept", "frames"))
tot = {}
for sdir in sorted(RUN.iterdir()):
    if not sdir.is_dir():
        continue
    for sp in sorted(sdir.iterdir()):
        if not sp.is_dir():
            continue
        subj = sp.name.split("_")[0]
        k = sp.name.split("_")[-1]
        n_b3d = "-"
        f = B3D / subj / f"{sp.name}.b3d"
        if f.exists():
            try:
                d = B3DReader(str(f)); n_b3d = d.n_trials; d.close()
            except Exception:
                pass
        csv_n = kept = frames = 0
        for td in sp.iterdir():
            kin = list(td.glob("*_kinematics.csv"))
            dyn = list(td.glob("*_dynamics.csv"))
            if not kin or not dyn:
                continue
            csv_n += 1
            gt = -pd.read_csv(dyn[0])["knee_angle_r"].values.astype(float)
            gt = gt[~np.isnan(gt)]
            if len(gt) >= 20 and np.max(np.abs(gt[None, :] if False else gt)) <= 150.0:
                kept += 1
                frames += int((gt != 0).sum())
        print("%-6s %-12s %8s %8d %8d %10d" % (subj, k, n_b3d, csv_n, kept, frames))
        t = tot.setdefault(subj, [0, 0, 0])
        t[0] += csv_n; t[1] += kept; t[2] += frames

print("\n按受试者汇总（csv trials / 保留 / 帧）")
for s, v in tot.items():
    print("  %-6s %4d / %4d / %6d" % (s, v[0], v[1], v[2]))
print("\nAB06 合计保留:", tot.get("AB06"))
