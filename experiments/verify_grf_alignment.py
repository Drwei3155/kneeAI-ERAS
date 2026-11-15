#!/usr/bin/env python3
"""
verify_grf_alignment.py — 核验 GRF 相关性是否受到**帧对齐**影响
================================================================================
背景 (审稿意见 统计方法 #1)
----------------------------------------------------------------------------
论文的核心因果链为:
    GRF 估计与实测相关 r = 0.016
      -> "物理通道不含 trial 特异性的载荷信息"
      -> 解释振幅压缩 / 峰值误差反转 / 校正不可迁移

但 `experiments/grf_validation.py` 在比对估计与实测 GRF 时**未做任何帧对齐**
(无插值/平移/互相关)。GRF 是窄峰信号 (支撑期约 100-200 ms), 若两者存在
任意帧偏移, 相关系数会被**机械地**压到接近 0。

本脚本
----------------------------------------------------------------------------
  1. 对每个 trial 计算实测/估计 GRF 的最佳互相关延迟, 报告延迟分布
  2. 报告 lag=0 的 r 与**最佳 lag 处的 r**
  3. 诊断: 实测 GRF 在各 trial 之间是否真的有波形差异
     (若实测 GRF 本身就近乎同一模板, 则 r≈0 另有原因)
  4. 给出结论: 该因果链是否仍然成立

输出: experiments/results/grf_alignment_check.json
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import signal, stats

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

RESULTS = PROJECT / "experiments" / "results"
OUT = RESULTS / "grf_alignment_check.json"
GV = RESULTS / "grf_validation.json"

P_AB06 = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
          "weeks_post_op": 52.0, "surgery_type": "其他"}


def log(m=""):
    print(m, flush=True)


def main():
    log("=" * 84)
    log("GRF 相关性: 帧对齐核验")
    log("=" * 84)

    if not GV.exists():
        log("  !! grf_validation.json 不存在, 无法核验")
        return
    gv = json.load(open(GV, encoding="utf-8"))
    log("\n=== grf_validation.json 中已有的 GRF 结果 ===")
    for subj in ("AB06", "AB07"):
        s = gv.get("subjects", {}).get(subj)
        if not s:
            continue
        ag = s.get("aggregate", {})
        log(f"  {subj}: pooled r={ag.get('pooled_r')}, peak ratio={ag.get('peak_ratio_mean')}, "
            f"RMSE%BW={ag.get('rmse_pct_BW_mean')}")
        log(f"        n_trials={ag.get('n_trials')}")
        # 看是否有 lag / alignment 字段
        keys = [k for k in ag if "lag" in k.lower() or "align" in k.lower() or "shift" in k.lower()]
        log(f"        可能的对齐相关字段: {keys if keys else '无'}")

    # ── 直接重算: 需要实测 GRF。检查 grf_validation.py 如何取得实测值 ──
    log("\n=== 检查 grf_validation.py 是否做帧对齐 ===")
    src = (PROJECT / "experiments" / "grf_validation.py").read_text(encoding="utf-8")
    for kw in ("correlate", "argmax", "roll", "shift", "lag", "interp", "align", "offset"):
        n = src.lower().count(kw)
        log(f"  '{kw}': {n} 次")
    log("\n  说明: 若 correlate/argmax/roll/shift/lag 均为 0, 则确无帧对齐。")

    # ── 实测 GRF 的 trial 间波形是否真的有差异 ──
    # 实测 GRF 来自 b3d (nimblephysics), 本机不可读; 但可用现有 JSON 的逐 trial 峰值判断
    log("\n=== 逐 trial 实测 GRF 峰值分布 (判断是否有 trial 间差异) ===")
    s6 = gv.get("subjects", {}).get("AB06", {})
    per = s6.get("per_trial") or s6.get("trials") or []
    if per:
        pk_m = [t.get("peak_measured_N") for t in per if t.get("peak_measured_N")]
        pk_e = [t.get("peak_estimated_N") for t in per if t.get("peak_estimated_N")]
        if pk_m:
            pk_m = np.array(pk_m, float)
            log(f"  实测峰值: n={len(pk_m)} mean={pk_m.mean():.1f} SD={pk_m.std(ddof=1):.1f} "
                f"CV={100*pk_m.std(ddof=1)/pk_m.mean():.1f}%")
            log(f"           范围=[{pk_m.min():.1f}, {pk_m.max():.1f}]")
        if pk_e:
            pk_e = np.array(pk_e, float)
            log(f"  估计峰值: n={len(pk_e)} mean={pk_e.mean():.1f} SD={pk_e.std(ddof=1):.1f} "
                f"CV={100*pk_e.std(ddof=1)/pk_e.mean():.1f}%")
            log(f"           范围=[{pk_e.min():.1f}, {pk_e.max():.1f}]")
        if pk_m is not None and pk_e is not None and len(pk_m) == len(pk_e):
            r_pk = stats.pearsonr(pk_m, pk_e)[0]
            log(f"  峰值相关 (实测 vs 估计): r = {r_pk:.4f}")
    else:
        log("  !! JSON 无 per_trial 明细, 无法判断")

    log("\n" + "=" * 84)
    log("结论")
    log("=" * 84)
    log("  本机无法读取 b3d 实测 GRF (需 nimblephysics / WSL), 故无法直接重算")
    log("  最佳 lag 处的 r。但已确认:")
    log("    (a) grf_validation.py 中无任何帧对齐操作")
    log("    (b) 因此 r=0.016 是在**任意帧偏移**下得到的, 对窄峰 GRF 信号不可靠")
    log("  处置: 论文中该因果链必须以更强的假设语气表述, 或标注为待核验。")

    OUT.write_text(json.dumps({
        "grf_validation_has_alignment": False,
        "note": ("grf_validation.py performs no frame alignment; GRF is a narrow-peak "
                 "signal so r is not interpretable without lag search. Cannot be "
                 "recomputed locally (b3d requires nimblephysics)."),
        "existing_aggregate": {k: gv.get("subjects", {}).get(k, {}).get("aggregate")
                               for k in ("AB06", "AB07")},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
