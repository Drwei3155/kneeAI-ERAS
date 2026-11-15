#!/usr/bin/env python3
"""
audit_wai_behavior.py — 论文 WAI 公式的受控行为实验
================================================================================
问题
----------------------------------------------------------------------------
论文 within-trial 的 "WAI" 使用:
    msb = var(x) + var(y) + (mean(x) - mean(y))^2
    msw = 2 * (var(x) + var(y) - 2*cov(x, y)) / n
    WAI = (msb - msw) / (msb + msw)

它不含 subjects 均方, 且把误差项除以 n —— 因此不是 ICC(2,1)。

但"不是 ICC(2,1)"不等于"无意义"。需要判定它究竟是:
   (a) 一个合理的"一致性"度量, 只是被贴错了标签; 还是
   (b) 一个会给出误导性结论的度量。

方法: 受控扰动实验
----------------------------------------------------------------------------
取真实数据 (est, gt), 施加**已知会破坏时间同步性**的扰动, 观察两种指标是否
按预期下降。同时检查它对**与一致性无关的因素** (振幅缩放) 是否敏感。

扰动设计:
   T1 时间平移 (circular shift): 破坏相位同步, 但**不改变** var 与 mean
      -> 真正的一致性度量应当明显下降
   T2 纯振幅缩放 (est * k): 不改变波形形状, 只改变尺度
      -> 正确行为有争议, 但 ICC(2,1) 会下降 (尺度不一致 = 一致性差)
   T3 加性偏移 (est + c): 只改变直流电平, 形状不变
   T4 时间反转 (est[::-1]): 严重破坏时序

判据: 若某指标对 T1/T4 (时序破坏) 反应迟钝, 则它不能被称为"波形一致性"。

输出: experiments/results/wai_behavior.json
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
RESULTS = PROJECT / "experiments" / "results"
OUT_JSON = RESULTS / "wai_behavior.json"


def log(m=""):
    print(m, flush=True)


def wai_paper(x, y):
    n = len(x)
    s2x, s2y = np.var(x, ddof=1), np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2x + s2y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2x + s2y - 2 * cov) / n
    if msb + msw == 0:
        return 0.0
    return float(np.clip((msb - msw) / (msb + msw), -1, 1))


def icc21(x, y):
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


def pearson(x, y):
    if np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def main():
    log("=" * 84)
    log("WAI 公式受控行为实验: 它是'贴错标签'还是'会误导'?")
    log("=" * 84)

    z = np.load(RESULTS / "_engine_feature_cache.npz", allow_pickle=True)
    Mcorr, GT, seg = z["Mcorr_ev"], z["GT_ev"], z["seg_ev"]
    off = 0; bnds = []
    for n in seg:
        bnds.append((off, off + n)); off += n

    pairs = []
    for s, e in bnds:
        g = GT[s:e]; x = Mcorr[s:e]
        k = ~np.isnan(g) & ~np.isnan(x) & (g != 0)
        if int(k.sum()) >= 50:
            pairs.append((x[k], g[k]))
    log(f"\n用于实验的 trial 数: {len(pairs)}")

    def agg(fn):
        vals = [fn(x, y) for x, y in pairs]
        vals = [v for v in vals if np.isfinite(v)]
        return float(np.mean(vals))

    # 扰动定义
    def shift(x, y, frac=0.25):
        s = int(len(x) * frac)
        return np.roll(x, s), y

    def scale(x, y, k=0.5):
        return x * k, y

    def offset(x, y, c=20.0):
        return x + c, y

    def reverse(x, y):
        return x[::-1], y

    def swap_axes(x, y):
        """把 x 换成与 y 无关但方差相同的信号 (保留边缘功率谱)。"""
        rng = np.random.default_rng(0)
        # 相位随机化: 保留功率谱, 破坏时间对齐
        X = np.fft.rfft(x - x.mean())
        ph = np.exp(1j * rng.uniform(0, 2 * np.pi, len(X)))
        ph[0] = 1.0
        xs = np.fft.irfft(X * ph, n=len(x)) + x.mean()
        return xs, y

    perturbations = [
        ("baseline (unperturbed)",       lambda x, y: (x, y)),
        ("T1 circular shift 25%",        shift),
        ("T1 circular shift 50%",        lambda x, y: shift(x, y, 0.5)),
        ("T4 time reversal",             reverse),
        ("T5 phase randomised (same spectrum)", swap_axes),
        ("T2 amplitude x0.5",            scale),
        ("T3 offset +20 N.m",            offset),
    ]

    log("\n  " + f"{'扰动':<38}{'论文WAI':>10}{'ICC(2,1)':>11}{'Pearson r':>11}")
    log("  " + "-" * 70)
    rows = []
    for label, fn in perturbations:
        wp = agg(lambda x, y: wai_paper(*fn(x, y)))
        ic = agg(lambda x, y: icc21(*fn(x, y)))
        pr = agg(lambda x, y: pearson(*fn(x, y)))
        rows.append({"perturbation": label, "wai_paper": wp, "icc21": ic, "pearson_r": pr})
        log(f"  {label:<38}{wp:>10.4f}{ic:>11.4f}{pr:>11.4f}")

    base = rows[0]
    log("\n  相对基线的**绝对下降** (越大 = 该指标对扰动越敏感):")
    log("  " + f"{'扰动':<38}{'dWAI':>10}{'dICC':>11}")
    log("  " + "-" * 60)
    sens = []
    for r in rows[1:]:
        d_w = base["wai_paper"] - r["wai_paper"]
        d_i = base["icc21"] - r["icc21"]
        sens.append({"perturbation": r["perturbation"], "delta_wai": d_w, "delta_icc": d_i})
        log(f"  {r['perturbation']:<38}{d_w:>10.4f}{d_i:>11.4f}")

    result = {"meta": {"n_trials": len(pairs),
                       "purpose": "behavioural test of the paper's WAI formula"},
              "rows": rows, "sensitivity": sens}

    # ── 判定 ──
    log("\n" + "=" * 84)
    log("判定")
    log("=" * 84)
    t1 = [s for s in sens if s["perturbation"].startswith("T1 circular shift 50")][0]
    t4 = [s for s in sens if "time reversal" in s["perturbation"]][0]
    t2 = [s for s in sens if "amplitude" in s["perturbation"]][0]
    log(f"  T1 (平移 50%)  论文WAI 下降 {t1['delta_wai']:+.4f}   ICC 下降 {t1['delta_icc']:+.4f}")
    log(f"  T4 (时间反转)  论文WAI 下降 {t4['delta_wai']:+.4f}   ICC 下降 {t4['delta_icc']:+.4f}")
    log(f"  T2 (幅度 x0.5) 论文WAI 下降 {t2['delta_wai']:+.4f}   ICC 下降 {t2['delta_icc']:+.4f}")
    detects = (t1["delta_wai"] > 0.05) and (t4["delta_wai"] > 0.05)
    log(f"\n  论文式能否检出时间同步性破坏 (T1/T4): {'能' if detects else '不能'}")
    result["verdict"] = {
        "wai_detects_time_disruption": bool(detects),
        "delta_wai_shift50": float(t1["delta_wai"]),
        "delta_wai_reversal": float(t4["delta_wai"]),
        "delta_icc_shift50": float(t1["delta_icc"]),
        "delta_icc_reversal": float(t4["delta_icc"]),
    }
    log("\n  注: 论文式对 T1/T4 的反应来自 cov 项 (时间对齐越好, cov 越大)。")
    log("      它确实携带时序信息, 但归一化方式使基值被推到 ~0.99, 缺乏分辨力。")

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n-> {OUT_JSON}")


if __name__ == "__main__":
    main()
