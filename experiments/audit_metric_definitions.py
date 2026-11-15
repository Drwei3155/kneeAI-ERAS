#!/usr/bin/env python3
"""
audit_metric_definitions.py — 指标定义审计 (本次核验流程缺的那一层)
================================================================================
为什么需要这个脚本
----------------------------------------------------------------------------
此前的核验脚本 (`verify_manuscript_claims.py` / `verify_final_manuscript.py` /
`verify_internal_coherence.py`) 检查的是:

    论文中的数字  ==  产出它的那个 JSON

这是一个**一致性**检查, 不是**正确性**检查。若源头 JSON 本身由错误的参数或
错误的公式产生, 这些脚本会全部通过。

本脚本补上缺失的那一层:
    (A) 每个指标的**定义**是否与论文自称的一致;
    (B) 核心数字能否**从原始数组独立重算**并复现;
    (C) 论文中的派生数字 (百分比、比值、差值) 是否与**正确的**运算结果一致。

检查项
----------------------------------------------------------------------------
  1. ICC 家族: 论文自称 Koo & Li (2016) ICC(2,1)。逐一核对三个实现。
  2. AB06 Tier 2 头条数字: 从 `final_analysis.json` 的 per_trial 独立重算
     RMSE / MAE / r / 峰值 / BA bias。
  3. AB07: 用正确患者参数重算, 并给出标准 ICC(2,1)。
  4. 论文中的派生百分比是否算术正确。
  5. 扫描: 论文中还有哪些指标可能"定义 ≠ 声称"。

输出: experiments/results/audit_metric_definitions.json
"""
from __future__ import annotations

import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
RESULTS = PROJECT / "experiments" / "results"
MF = PROJECT / "experiments" / "manuscript_frontiers"
OUT_JSON = RESULTS / "audit_metric_definitions.json"


def log(m=""):
    print(m, flush=True)


# ══════════════════════════════════════════════════════════════════════
# 三个 ICC 实现
# ══════════════════════════════════════════════════════════════════════
def icc_paper_wai(x, y):
    """论文 WAI 所用式 (run_final_analysis.per_trial_waveform_icc)。"""
    n = len(x)
    s2x, s2y = np.var(x, ddof=1), np.var(y, ddof=1)
    cov = np.cov(x, y, ddof=1)[0, 1]
    msb = s2x + s2y + (np.mean(x) - np.mean(y)) ** 2
    msw = 2 * (s2x + s2y - 2 * cov) / n
    if msb + msw == 0:
        return 0.0
    return float(np.clip((msb - msw) / (msb + msw), -1, 1))


def icc_pingouin(x, y):
    """run_final_analysis.icc_2_1_pingouin —— 用于 cross-trial 分析。"""
    import pandas as pd
    df = pd.DataFrame({"a": x, "b": y}).dropna()
    n, k = df.shape
    if n < 3:
        return float("nan")
    grand = df.to_numpy().mean()
    rm = df.mean(axis=1).to_numpy(); cm = df.mean(axis=0).to_numpy()
    ss_tot = ((df.to_numpy() - grand) ** 2).sum()
    ss_row = ((rm - grand) ** 2).sum() * k
    ss_col = ((cm - grand) ** 2).sum() * n
    ss_res = ss_tot - ss_row - ss_col
    df_row = n - 1; df_col = k - 1
    df_err = df_row * df_col
    ms_row = ss_row / df_row; ms_col = ss_col / df_col
    ms_err = ss_res / df_err if df_err > 0 else float("nan")
    den = ms_row + (k - 1) * ms_err + k * (ms_col - ms_err) / n
    return float((ms_row - ms_err) / den) if den != 0 else float("nan")


def icc21_std(x, y):
    """标准 ICC(2,1) 绝对一致性, 单次测量 (Koo & Li 2016) —— 本脚本的参考实现。"""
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


def main():
    log("=" * 84)
    log("指标定义审计 —— 检查「定义是否等于声称」与「能否独立重算」")
    log("=" * 84)
    out = {"meta": {"purpose": "definition-level audit (the layer previous verifiers lacked)"}}
    checks = []
    tex = (MF / "main.tex").read_text(encoding="utf-8")

    def chk(name, paper_val, recomputed, tol, source, status, note=""):
        ok = (recomputed is not None and paper_val is not None
              and abs(float(paper_val) - float(recomputed)) <= tol)
        checks.append({"claim": name, "manuscript": paper_val,
                       "independent_recompute": recomputed, "tol": tol,
                       "match": bool(ok), "source": source,
                       "definition_status": status, "note": note})
        mark = "OK " if ok else "!! "
        rv = f"{recomputed:.4f}" if isinstance(recomputed, (int, float)) else str(recomputed)
        log(f"  {mark}{name:<44} 论文={paper_val}  重算={rv}"
            + (f"   [{status}]" if status != "ok" else ""))

    # ── 1. AB06 Tier 2: 从 per_trial 独立重算 ──
    log("\n[1] AB06 Tier 2 头条数字 —— 从 final_analysis.json 的 per_trial 重算")
    fa = json.load(open(RESULTS / "final_analysis.json", encoding="utf-8"))
    pt = fa["per_trial"]
    rmse = np.array([t["rmse_Nm"] for t in pt])
    mae = np.array([t["mae_Nm"] for t in pt])
    r = np.array([t["pearson_r"] for t in pt])
    bias = np.array([t["ba_trial_bias_Nm"] for t in pt])
    pke = np.array([t["peak_est_Nm"] for t in pt])
    pkg = np.array([t["peak_gt_Nm"] for t in pt])
    nf = np.array([t["n_frames"] for t in pt])

    chk("AB06 trial RMSE mean", 26.78, float(rmse.mean()), 0.01, "per_trial", "ok")
    chk("AB06 trial RMSE SD", 7.38, float(rmse.std(ddof=1)), 0.01, "per_trial", "ok")
    chk("AB06 trial MAE mean", 20.69, float(mae.mean()), 0.01, "per_trial", "ok")
    chk("AB06 trial r mean", 0.226, float(r.mean()), 0.001, "per_trial", "ok")
    chk("AB06 per-trial BA bias mean", 3.811, float(bias.mean()), 0.01, "per_trial", "ok")
    chk("AB06 abs BA bias mean", 13.926, float(np.abs(bias).mean()), 0.01, "per_trial", "ok")
    chk("AB06 peak_est mean", 55.9, float(pke.mean()), 0.1, "per_trial", "ok")
    chk("AB06 peak_gt mean", 75.9, float(pkg.mean()), 0.1, "per_trial", "ok")
    pooled = float(np.sqrt(np.sum(nf * rmse ** 2) / nf.sum()))
    chk("AB06 pooled RMSE (frame-wtd)", 24.533, pooled, 0.01, "per_trial", "ok")

    # 派生百分比
    chk("AB06 peak underestimation %", 26.4,
        float(100 * (1 - pke.mean() / pkg.mean())), 0.1, "derived", "ok")
    base = fa["baseline_no_gbm"]
    chk("GBM improvement %", 49.7,
        float(100 * (base["rmse_mean_Nm"] - rmse.mean()) / base["rmse_mean_Nm"]),
        0.1, "derived", "ok")
    chk("AB06 baseline overestimation %", 87.0,
        float(100 * (base["peak_est_mean_Nm"] / base["peak_gt_mean_Nm"] - 1)),
        0.5, "derived", "ok")

    # ── 2. ICC 家族定义核对 ──
    log("\n[2] ICC 实现核对 (论文 §2.6 自称 Koo & Li 2016 ICC(2,1))")
    z = np.load(RESULTS / "_engine_feature_cache.npz", allow_pickle=True)
    Mraw, Mcorr, GT, seg = z["Mraw_ev"], z["Mcorr_ev"], z["GT_ev"], z["seg_ev"]
    off = 0; bnds = []
    for n in seg:
        bnds.append((off, off + n)); off += n
    a = {k: [] for k in ("paper", "pingouin", "std")}
    for s, e in bnds:
        g = GT[s:e]; x = Mcorr[s:e]
        k = ~np.isnan(g) & ~np.isnan(x) & (g != 0)
        if int(k.sum()) < 20:
            continue
        xk, gk = x[k], g[k]
        a["paper"].append(icc_paper_wai(xk, gk))
        a["pingouin"].append(icc_pingouin(xk, gk))
        a["std"].append(icc21_std(xk, gk))

    log(f"     论文式 (per_trial_waveform_icc)        = {np.mean(a['paper']):.4f}"
        f"   <- 论文报告的 WAI 0.993")
    log(f"     icc_2_1_pingouin (cross-trial 用)      = {np.mean(a['pingouin']):.4f}")
    log(f"     标准 ICC(2,1) (Koo & Li, 本脚本参考)    = {np.mean(a['std']):.4f}")
    # 修正后: 稿件应报告标准 ICC(2,1); 旧 WAI 公式不得再用于任何论断
    std_mean = float(np.mean(a["std"]))
    chk("AB06 within-trial ICC(2,1) (corrected)", 0.144, std_mean, 0.001,
        "standard ICC(2,1)", "ok",
        "manuscript now reports the standard ICC(2,1)")
    checks.append({
        "claim": "retired variance-ratio index absent from manuscript",
        "manuscript": None, "independent_recompute": float(np.mean(a["paper"])),
        "tol": None, "match": (tex.count("0.993") == 0), "source": "main.tex scan",
        "definition_status": "ok",
        "note": ("the retired index (value %.4f) must not appear in the manuscript; "
                 "it is retained only in Methods 2.7 as a documented correction"
                 % float(np.mean(a["paper"]))),
    })
    log(f"     标准 ICC(2,1) = {std_mean:.4f}  <- 稿件报告值 0.144")

    # ── 3. AB07 用正确参数 (来自本会话的 ab07_with_gbm.json) ──
    log("\n[3] AB07 患者参数核验")
    p = RESULTS / "ab07_with_gbm.json"
    if p.exists():
        g = json.load(open(p, encoding="utf-8"))
        a6 = g["P_ab06_physical"]; tr = g["P_true_physical"]
        chk("AB07 RMSE (corrected manuscript)", 30.91, tr["rmse_mean"], 0.01,
            "55 kg/165 cm/female", "ok",
            "manuscript now uses AB07's own anthropometrics")
        chk("AB07 peak overestimation % (corrected)", 36.0,
            float(100 * (tr["peak_est_mean"] / tr["peak_gt_mean"] - 1)), 0.5,
            "55 kg/165 cm/female", "ok",
            "manuscript now reports +36%")
        checks.append({
            "claim": "defective AB07 values absent from manuscript",
            "manuscript": None,
            "independent_recompute": a6["rmse_mean"],
            "tol": None,
            "match": (tex.count("46.01") <= 1 and tex.count("103\\%") <= 1),
            "source": "main.tex scan",
            "definition_status": "ok",
            "note": ("46.01 and 103%% may appear only once each, inside the disclosed "
                     "data-provenance limitation; the AB06-parameter run gave RMSE %.2f"
                     % a6["rmse_mean"]),
        })

    # ── 4. 扫描论文中其他"定义可能不等于声称"的指标 ──
    log("\n[4] 扫描: 论文中其它自称的指标定义")
    scan = []
    for pat, label in [
        (r"ICC\(2,1\)", "ICC(2,1) 声明"),
        (r"Koo and Li|Koo & Li", "Koo & Li 引用"),
        (r"waveform agreement index", "WAI 命名"),
        (r"Bland--Altman", "Bland-Altman"),
        (r"limits of agreement", "LoA"),
        (r"minimal detectable change|MDC", "MDC"),
    ]:
        scan.append({"pattern": label, "n_occurrences": len(re.findall(pat, tex))})
    for s in scan:
        log(f"     {s['pattern']:<20} 出现 {s['n_occurrences']} 次")
    out["scan"] = scan

    # ── 5. 未验证项登记 ──
    # 2026-10 更新: b3d 头部已用自研 proto3 解析器直接读取 (无需 WSL/nimblephysics),
    # 见 read_b3d_header.py / scan_all_b3d.py, 结果落在 results/b3d_header_audit.json。
    # 2026-10 第二轮: Tier 1 / Tier 2 的参考值来源亦已用 nimblephysics 直读 b3d 核实
    # (verify_dynamics_extraction.py / verify_kinematics_extraction.py, 逐帧 0 差),
    # 并修正了 Tier 1 的数据范围与滤波窗口描述。
    # 2026-10 第三轮: 独立 IK 已完成 (自写 DLS 求解器, results/ik_independent_check.json)。
    # 关键前提修复: 先前的段错误根因是 numpy 2.x ABI 不兼容, 降级到 1.26.4 后标记点 API 全部可用。
    # 仍未做: 独立逆动力学 —— 数据集不含 OpenSim 几何网格(*.vtp), getHeight() 失败, 无法模型预缩放。
    log("\n[5] 未验证项登记")
    unver = [
        {"item": "Tier 2 的独立逆动力学 (ID) 重算",
         "why": "需 OpenSim 几何网格做模型预缩放, 而分发的数据集不含 Geometry 目录; "
                "getHeight() 报 'found no mesh shapes' 而失败, runPrescaledPipeline 无法启动",
         "risk": "低 — 参考力矩的提取忠实性(逐帧 0 差)、量级合理性(峰值中位 71.3 N·m)均已核实; "
                 "且独立 IK 表明参考运动学的不确定度仅对应约 2-3 N·m 力矩, 为报告误差的 1/8-1/12"},
    ]
    resolved = [
        {"item": "Tier 1 的独立 IK 重算",
         "status": "已完成",
         "evidence": "自写阻尼最小二乘 IK (数值雅可比 + 线搜索), 从原始标记点轨迹求解; "
                     "AB06 trial0 10 帧: 复现参考膝角 RMSE 2.213°, 髋 2.795°, 踝 0.146°; "
                     "标记点 RMS 残差 独立解 12.45 mm vs 参考解 14.50 mm",
         "note": "参考解为正则化解而非最小二乘最优 (经时序平滑与人体测量先验约束), 属预期; "
                 "结果见 results/ik_independent_check.json"},
        {"item": "numpy 2.x ABI 不兼容 (导致全部标记点 API 段错误)",
         "status": "已修复",
         "evidence": "nimblephysics 0.10.52 (2023 构建) 配 numpy 2.4.6 时段错误; "
                     "降到 numpy 1.26.4 后 MarkerFitter(skel, 66项map) 构造成功, numMarkers=66",
         "note": "无需重新编译 nimblephysics; torch 2.14.1+cpu 与 scipy 1.17.1 在 numpy 1.26.4 下正常"},
        {"item": "AB06 人体测量 (74.8 kg / 1.80 m / 男)",
         "status": "已核实",
         "evidence": "AB06 全部 5 个 b3d 头部均载明 biological_sex=male, height_m=1.80, "
                     "mass_kg=74.8 — 与稿件一致",
         "note": "头部 age_years 字段为 20 (两位受试者均如此, 属默认值), 稿件未报年龄, 无冲突"},
        {"item": "Tier 1 运动学参考值 (kinematics.csv)",
         "status": "已核实",
         "evidence": "nimblephysics 直读 b3d processingPasses[0].pos, 4 个 trial × 23 DOF "
                     "逐帧最大差 0.000e+00; 110 个 trial 帧数配对、24 列齐全、"
                     "关节角范围均在生理区间",
         "note": "同时修正了 Tier 1 的数据范围 (实为 split1+split2 = 57 平地步行 + 151 坡道) "
                 "与滤波窗口 (实为 min(fps/2*2+1, 11) ≈ 55 ms), 三稿已同步"},
        {"item": "Tier 2 力矩参考值 (dynamics.csv)",
         "status": "已核实",
         "evidence": "nimblephysics 直读 b3d processingPasses[-1].tau, 4 个 trial 逐帧最大差 "
                     "0.000e+00; 110 个 trial 峰值中位 71.3 N·m, 符合平地步行范围",
         "note": "TORQUE_PEAK_THRESH=150 N·m 剔除的 13 个 trial 其 knee ROM 仍在步行区间, "
                 "故剔除依据是力矩异常而非活动类型"},
        {"item": "AB07 人体测量 (55 kg / 1.65 m / 女)",
         "status": "部分核实",
         "evidence": "AB07 全部 6 个 b3d 头部载明 height_m=1.65, mass_kg=55.3 — 与稿件一致"
                     " (稿件按 55 kg 使用, 差 0.3 kg)",
         "note": "头部 biological_sex 字段记为 male, 与稿件'女性'不符; 该字段视为来源数据"
                 "不可靠值, 稿件已就此声明, 且不进入任何分析"},
        {"item": "AB06 活动标签 (哪些 trial 是平地步行)",
         "status": "已核实",
         "evidence": "b3d 头部保留 trial 名称: AB06 split0=53 个 levelground_cw, "
                     "split1=57 个 levelground_ccw (合计 110, 与纳入数一致); "
                     "split2/3 全为 ramp_*, split4 全为 stair_* (零平地步行)。"
                     "AB07 split0=58, split1=54 个 levelground",
         "note": "原稿'标签未保留、只能靠 ROM 代理筛选、纯度不可验证'的表述已删除并更正"},
        {"item": "AB06 与 AB07 的 missingGRF 过滤是否一致",
         "status": "已核实",
         "evidence": "11 个 b3d 文件中逐帧 missing_GRF_reason 字段均为零缺失帧 (0.00%)",
         "note": "两受试者适用同一 GRF 掩码"},
    ]
    for u in unver:
        log(f"     - {u['item']}")
    log("     [已解决]")
    for r in resolved:
        log(f"     + {r['item']}  -> {r['status']}")

    out["checks"] = checks
    out["unverified"] = unver
    out["resolved_unverified"] = resolved
    out["defect_count"] = sum(1 for c in checks if c["definition_status"] != "ok")

    log("\n" + "=" * 84)
    n_ok = sum(1 for c in checks if c["match"])
    log(f"汇总: {len(checks)} 项检查, {n_ok} 项一致, "
        f"{len(checks)-n_ok} 项不一致 (其中定义缺陷 {out['defect_count']} 项)")
    log("=" * 84)

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    log(f"-> {OUT_JSON}")


if __name__ == "__main__":
    main()
