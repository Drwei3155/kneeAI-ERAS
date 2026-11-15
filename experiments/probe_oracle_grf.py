#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_oracle_grf.py — 验证纯 Python b3d 解析器与 CSV trial 的索引/帧数一致性，
并复算 grf_validation.json 中已知的实测峰值（AB06 trial0 = 951.6 N）。
"""
import json
import sys
from pathlib import Path

import numpy as np

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
sys.path.insert(0, str(PROJECT / "experiments"))
sys.path.insert(0, str(PROJECT))

from read_b3d_frames import B3D

B3D_BASE = Path(r"E:\muscle\ke9.0\open source data")
TRIALS = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"


def main():
    b3d_path = B3D_BASE / "AB06" / "AB06_split0.b3d"
    d = B3D(str(b3d_path))
    print("file:", b3d_path.name)
    print("n_trials:", d.n_trials, " sensor_frame_size:", d.sensor_frame_size,
          " pass_frame_size:", d.pass_frame_size)
    for t in range(5):
        p = d._plan[t]
        print("  T%-3d len=%-5d passes=%d  name=%s" % (t, p["length"], p["n_passes"], (p["name"] or "")[:40]))

    # 与 CSV 帧数比对
    split_dir = TRIALS / "AB06_split0"
    csv_dirs = sorted([x for x in split_dir.iterdir() if x.is_dir()],
                      key=lambda x: int(x.name.split("_")[1]))
    print("\nCSV trial dirs:", len(csv_dirs), " first:", [x.name for x in csv_dirs[:5]])
    mism = []
    for cdir in csv_dirs:
        idx = int(cdir.name.split("_")[1])
        kf = list(cdir.glob("*_kinematics.csv"))
        if not kf:
            continue
        import pandas as pd
        n_rows = len(pd.read_csv(kf[0]))
        if idx < d.n_trials:
            n_b3d = d.trial_length(idx)
            if n_rows != n_b3d:
                mism.append((idx, n_rows, n_b3d))
    print("frame-count mismatches:", len(mism), mism[:5])

    # 复算 trial0 峰值，和 grf_validation.json 对照
    p = d._plan[0]
    pass_no = p["n_passes"] - 1
    vals = [d.vertical_grf(0, f, pass_no) for f in range(p["length"])]
    vals = np.array(vals, dtype=float)
    print("\nT0 vertical GRF: n=%d min=%.1f max=%.1f mean=%.1f"
          % (len(vals), np.nanmin(vals), np.nanmax(vals), np.nanmean(vals)))
    print("expected (grf_validation.json trial0 peak_gt_N): 951.6")
    d.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
