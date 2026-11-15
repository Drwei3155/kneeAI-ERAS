#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_grf_from_b3d.py — 用自研纯 Python 读取器独立复核论文的"实测 GRF"基线 (精确匹配版)
================================================================================
按 grf_validation.json 中逐 trial 的 (split, trial) 精确匹配, 复核:
    AB06  实测平均峰值垂直 GRF 应为 934.9 N
    AB07  实测平均峰值垂直 GRF 应为 725.0 N
全部计算不经 nimblephysics。
"""
import io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_b3d_frames import B3D

ROOT = r"E:\muscle\ke9.0\open source data"
RES = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\grf_validation.json"
OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\grf_b3d_recheck.json"

ref = json.load(io.open(RES, encoding="utf-8"))
ref = ref.get("subjects", ref)

report = {}
for sub, splits in (("AB06", ["AB06_split0", "AB06_split1"]),
                    ("AB07", ["AB07_split0", "AB07_split1"])):
    print("=" * 94)
    print(sub)
    print("=" * 94)

    # 打开所有 split, 建立 "splitN" -> B3D 句柄 (JSON 中的 split 字段是 "split0" 形式)
    handles = {}
    for sp in splits:
        handles[sp.replace(sub + "_", "")] = B3D(os.path.join(ROOT, sub, sp + ".b3d"))

    trials = ref[sub]["trials"]
    print("  待复核 trial 数: %d" % len(trials))

    peaks, n_ok, n_fail, mism = [], 0, 0, 0
    for t in trials:
        sp = t["split"]
        ti = int(t["trial"])
        nf = int(t["n_frames"])
        d = handles.get(sp)
        if d is None:
            n_fail += 1
            continue
        # JSON 的 n_frames 是"剔除 GT==0 帧"之后的帧数, 可 <= b3d 的 trial_length
        if ti >= d.n_trials or nf > d.trial_length(ti):
            mism += 1
            n_fail += 1
            continue
        try:
            vals = [d.vertical_grf(ti, f) for f in range(nf)]
        except Exception:
            n_fail += 1
            continue
        peaks.append(max(vals))
        n_ok += 1
    for d in handles.values():
        d.close()

    body_w = ref[sub]["aggregate"]["body_weight_N"]
    claimed = ref[sub]["aggregate"]["peak_gt_mean_N"]
    mean_peak = sum(peaks) / len(peaks) if peaks else 0.0
    print("  帧数/索引不匹配 %d 个; 读取失败 %d 个" % (mism, n_fail - mism))
    print()
    print("  独立复核 (%d/%d 个 trial):" % (n_ok, len(trials)))
    print("    实测平均峰值垂直 GRF = %.2f N" % mean_peak)
    print("    论文/JSON 声称        = %.2f N" % claimed)
    dv = mean_peak - claimed
    print("    偏差                  = %+.2f N  (%+.3f%%)" % (dv, 100.0 * dv / claimed if claimed else 0))
    print("    体重归一化            = %.3f BW   (体重 %.1f N)" % (mean_peak / body_w, body_w))

    report[sub] = dict(n_trials_checked=n_ok, n_trials_total=len(trials),
                       mean_peak_grf_N=round(mean_peak, 2),
                       claimed_peak_gt_mean_N=claimed,
                       diff_N=round(dv, 2),
                       diff_pct=round(100.0 * dv / claimed, 3) if claimed else None,
                       body_weight_N=body_w)
    print()

os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(report, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("-> %s" % OUT)
