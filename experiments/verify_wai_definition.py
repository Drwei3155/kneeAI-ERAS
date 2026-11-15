#!/usr/bin/env python3
"""
verify_wai_definition.py — 核验论文 WAI 与标准 ICC(2,1) 的差异
================================================================================
发现
----------------------------------------------------------------------------
论文中所有 "within-trial waveform agreement index (WAI)" 均由下列函数产生
(`run_final_analysis.py::per_trial_waveform_icc`, 以及
 `validate_biomech_vs_addbiomechanics.py::_icc_2_1`, 二者同式):

    msb = var(x) + var(y) + (mean(x) - mean(y))**2
    msw = 2 * (var(x) + var(y) - 2*cov(x, y)) / n
    WAI = (msb - msw) / (msb + msw)

问题: **该式不是 ICC(2,1)**。标准 ICC(2,1) (Koo & Li 2016, 论文 Section 2.6
自述采用) 为

    ICC(2,1) = (MSR - MSE) / (MSR + (k-1)*MSE + k*(MSC - MSE)/n)

关键差异: 上式把误差项除以了 n, 且未包含 subjects 均方 (MSR)。后果是
**该指标随 trial 长度 n 单调增大** —— 对 1000+ 帧的步态 trial, 它会趋于 1,
即使两条曲线毫无时间同步性。

本脚本
----------------------------------------------------------------------------
1. 在 AB06 GBM-corrected 数据上同时计算两种指标, 给出对照;
2. 用**同一段数据的不同长度子集**直接展示该指标随 n 膨胀而标准 ICC 稳定;
3. 给出 AB07 的两种指标 (论文参数 与 真实参数, 物理与 GBM 各一)。

输出: experiments/results/wai_definition_check.json
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

OUT_JSON = PROJECT / "experiments" / "results" / "wai_definition_check.json"
AB06_DIR = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
AB07_DIR = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab07_trials"
MODEL = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"

P_AB06 = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
          "weeks_post_op": 52.0, "surgery_type": "其他"}
P_AB07 = {"weight": 55.0, "height": 165.0, "age": 28, "gender": "女",
          "weeks_post_op": 52.0, "surgery_type": "其他"}


def log(m=""):
    print(m, flush=True)


def wai_paper(x, y):
    """论文所用式 (实为方差比, 随 n 膨胀)。"""
    n = len(x)
    s2x, s2y = np.var(x, ddof=1), np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2x + s2y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2x + s2y - 2 * cov) / n
    if msb + msw == 0:
        return 0.0
    return float(np.clip((msb - msw) / (msb + msw), -1, 1))


def icc21(x, y):
    """标准 ICC(2,1) 绝对一致性, 单次测量 (Koo & Li 2016)。"""
    d = np.column_stack([x, y]); n, k = d.shape
    if n < 3:
        return float("nan")
    grand = d.mean(); rm = d.mean(axis=1); cm = d.mean(axis=0)
    ss_tot = ((d - grand) ** 2).sum()
    ss_row = ((rm - grand) ** 2).sum() * k
    ss_col = ((cm - grand) ** 2).sum() * n
    ss_err = ss_tot - ss_row - ss_col
    msr = ss_row / (n - 1); msc = ss_col / (k - 1)
    mse = ss_err / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / den) if den != 0 else float("nan")


def collect(root, splits, params, corr_model, label, max_trials=None):
    """跑引擎, 返回 [(est, gt), ...] (已按论文口径掩码)。"""
    pub = None
    out = []
    for sp in splits:
        d = root / sp
        if not d.is_dir():
            continue
        for td in sorted(x for x in d.glob("trial_*") if x.is_dir()):
            kin = sorted(td.glob("*kinematics*.csv"))
            dyn = sorted(td.glob("*dynamics*.csv"))
            if not kin or not dyn:
                continue
            dk = pd.read_csv(kin[0]); dd = pd.read_csv(dyn[0])
            if "knee_angle_r" not in dk.columns:
                continue
            angle = dk["knee_angle_r"].values.astype(float)
            gt = -dd["knee_angle_r"].values.astype(float)
            dt = float(np.mean(np.diff(dk["time"]))) if len(dk) > 1 else 0.005
            fps = 1.0 / max(dt, 0.0001)
            if float(np.nanmax(np.abs(gt))) > 150.0:
                continue
            rom = float(np.nanmax(angle) - np.nanmin(angle))
            if rom < 20.0 or rom > 85.0:
                continue
            hip = dk.get("hip_flexion_r", pd.Series(np.zeros(len(dk)))).values
            ankle = dk.get("ankle_angle_r", pd.Series(np.zeros(len(dk)))).values
            seg = BodySegmentParams(params)
            eng = BiomechEngine(seg, position="站立", correction_model=corr_model)
            bio = eng.process(angles_deg=angle.tolist(), fps=fps, frame_phases=None,
                              gait_speed_ms=1.2, hip_angles_deg=hip.tolist(),
                              ankle_angles_deg=ankle.tolist())
            est = np.array(bio["torque_net"])
            m = min(len(est), len(gt))
            est, gt = est[:m], gt[:m]
            k = ~np.isnan(est) & ~np.isnan(gt) & (gt != 0)
            if int(k.sum()) < 20:
                continue
            out.append((est[k], gt[k]))
            if max_trials and len(out) >= max_trials:
                return out
    log(f"  {label}: {len(out)} trials")
    return out


def summarise(pairs):
    wp = np.array([wai_paper(x, y) for x, y in pairs])
    ic = np.array([icc21(x, y) for x, y in pairs])
    return {
        "n_trials": len(pairs),
        "mean_frames": float(np.mean([len(x) for x, _ in pairs])),
        "wai_paper_mean": float(np.nanmean(wp)),
        "wai_paper_sd": float(np.nanstd(wp, ddof=1)),
        "icc21_mean": float(np.nanmean(ic)),
        "icc21_sd": float(np.nanstd(ic, ddof=1)),
    }


def main():
    log("=" * 80)
    log("WAI 定义核验: 论文式 vs 标准 ICC(2,1)")
    log("=" * 80)

    result = {"meta": {
        "issue": ("The paper's within-trial 'WAI' is not ICC(2,1); its error term is "
                  "divided by n and it omits the between-subject mean square, so it "
                  "increases with trial length."),
        "paper_formula": "msb=vx+vy+db^2; msw=2*(vx+vy-2cov)/n; (msb-msw)/(msb+msw)",
        "standard_formula": "ICC(2,1)=(MSR-MSE)/(MSR+(k-1)MSE+k(MSC-MSE)/n)",
    }}

    # ── AB06: 两指标对照 ──
    log("\n[1/3] AB06 (GBM-corrected, 论文主结果) ...")
    a6 = collect(AB06_DIR, ["AB06_split0", "AB06_split1"], P_AB06, str(MODEL),
                 "AB06 GBM")
    s6 = summarise(a6)
    log(f"  论文式 WAI   = {s6['wai_paper_mean']:.4f} ± {s6['wai_paper_sd']:.4f}"
        f"   (论文报告 0.993 ± 0.005)")
    log(f"  标准 ICC(2,1) = {s6['icc21_mean']:.4f} ± {s6['icc21_sd']:.4f}")
    log(f"  平均帧数 = {s6['mean_frames']:.0f}")
    result["AB06_gbm"] = s6

    # ── 长度依赖实证: 同一 trial 的不同长度前缀 ──
    log("\n[2/3] 长度依赖性实证 (同一 trial 的前 N 帧) ...")
    x, y = a6[0]
    lens = [50, 100, 200, 400, 800]
    lens = [L for L in lens if L <= len(x)]
    dep = []
    log(f"  {'n':>6}{'论文式WAI':>13}{'标准ICC(2,1)':>15}")
    for L in lens:
        wp = wai_paper(x[:L], y[:L]); ic = icc21(x[:L], y[:L])
        dep.append({"n": L, "wai_paper": wp, "icc21": ic})
        log(f"  {L:>6}{wp:>13.4f}{ic:>15.4f}")
    # 平均长度依赖 (多个 trial)
    log("\n  多 trial 平均 (前 N 帧):")
    dep_mean = []
    log(f"  {'n':>6}{'论文式WAI':>13}{'标准ICC(2,1)':>15}")
    for L in lens:
        wps = [wai_paper(xx[:L], yy[:L]) for xx, yy in a6 if len(xx) >= L]
        ics = [icc21(xx[:L], yy[:L]) for xx, yy in a6 if len(xx) >= L]
        dep_mean.append({"n": L, "wai_paper": float(np.mean(wps)),
                         "icc21": float(np.mean(ics)), "n_trials": len(wps)})
        log(f"  {L:>6}{np.mean(wps):>13.4f}{np.mean(ics):>15.4f}   (n={len(wps)})")
    result["length_dependence_single_trial"] = dep
    result["length_dependence_mean"] = dep_mean

    # ── AB07: 四种条件 ──
    log("\n[3/3] AB07 ...")
    conds = [
        ("AB06 params, physical", P_AB06, None),
        ("AB06 params, +GBM",     P_AB06, str(MODEL)),
        ("AB07 params, physical", P_AB07, None),
        ("AB07 params, +GBM",     P_AB07, str(MODEL)),
    ]
    ab07 = {}
    for label, par, cm in conds:
        pairs = collect(AB07_DIR, ["AB07_split0", "AB07_split1"], par, cm, label)
        s = summarise(pairs)
        ab07[label] = s
        log(f"  {label:<24} 论文式WAI={s['wai_paper_mean']:.4f}  "
            f"ICC(2,1)={s['icc21_mean']:.4f}")
    result["AB07_conditions"] = ab07
    log(f"\n  论文报告 AB07 WAI = 0.995 ± 0.003 (对应 'AB06 params, physical')")

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n-> {OUT_JSON}")


if __name__ == "__main__":
    main()
