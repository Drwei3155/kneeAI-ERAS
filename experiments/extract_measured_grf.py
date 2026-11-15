#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_measured_grf.py — 用纯 Python b3d 解析器抽取 AB06 split0+1 的实测垂直 GRF
=================================================================================
输出: experiments/results/measured_grf_ab06.npz
      key = "<split>_t<trial>"  value = float32 数组 (N)

同时打印与 grf_validation.json 汇总值（peak_gt_mean=934.9 N, 97 trials）的对照，
用于校验解析器与 nimblephysics 路线是否一致。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
sys.path.insert(0, str(PROJECT / "experiments"))
from read_b3d_frames import B3D  # noqa: E402

B3D_BASE = Path(r"E:\muscle\ke9.0\open source data")
TRIALS = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
OUT_NPZ = PROJECT / "experiments" / "results" / "measured_grf_ab06.npz"
OUT_JSON = PROJECT / "experiments" / "results" / "measured_grf_ab06_summary.json"
SPLITS = ["AB06_split0", "AB06_split1"]
TORQUE_PEAK_THRESH = 150.0


def main():
    t0 = time.time()
    store = {}
    per_split = {}
    for split in SPLITS:
        b3d_path = B3D_BASE / "AB06" / f"{split}.b3d"
        d = B3D(str(b3d_path))
        split_dir = TRIALS / split
        csv_dirs = sorted([x for x in split_dir.iterdir() if x.is_dir()],
                          key=lambda x: int(x.name.split("_")[1])) if split_dir.exists() else []
        ok, skipped_peak, n_frames = 0, 0, 0
        for cdir in csv_dirs:
            idx = int(cdir.name.split("_")[1])
            if idx >= d.n_trials:
                continue
            p = d._plan[idx]
            pass_no = p["n_passes"] - 1
            vals = np.array([d.vertical_grf(idx, f, pass_no) for f in range(p["length"])],
                            dtype=np.float64)
            # 峰值过滤与主分析一致（仅用于统计层面：主分析按 CSV dynamics 过滤）
            dyn = cdir / f"{split}_dynamics.csv"
            try:
                import pandas as pd
                pk = float(np.max(np.abs(-pd.read_csv(dyn)["knee_angle_r"].values)))
            except Exception:
                pk = np.inf
            if pk > TORQUE_PEAK_THRESH:
                skipped_peak += 1
                continue
            store[f"{split}_t{idx}"] = vals.astype(np.float32)
            ok += 1
            n_frames += len(vals)
        per_split[split] = {"n_trials": ok, "n_frames": int(n_frames),
                            "excluded_peak": skipped_peak}
        print(f"[{split}] trials={ok} frames={n_frames} excluded(peak)={skipped_peak}")
        d.close()

    np.savez_compressed(OUT_NPZ, **store)
    peaks = [float(np.max(v)) for v in store.values()]
    summary = {
        "n_trials": len(store),
        "n_frames": int(sum(len(v) for v in store.values())),
        "peak_mean_N": float(np.mean(peaks)),
        "peak_sd_N": float(np.std(peaks, ddof=1)),
        "peak_median_N": float(np.median(peaks)),
        "per_split": per_split,
        "reference_grf_validation_json": {
            "peak_gt_mean_N": 934.9, "n_trials": 97},
        "elapsed_s": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
