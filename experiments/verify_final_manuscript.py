"""
最终核对：直接从当前 main.tex 抽出关键数值，与权威来源（final_analysis.json /
tier1_kinematic_validation.json / grf_validation.json / run_ab07_physical / 原始 CSV）比对。
"""
import json, os, re, glob
import numpy as np, pandas as pd

P = r"E:\muscle\ke9.0\kneeAI-ERAS"
R = os.path.join(P, "experiments", "results")
MF = os.path.join(P, "experiments", "manuscript_frontiers", "main.tex")

TEX = open(MF, encoding="utf-8").read()
FINAL = json.load(open(os.path.join(R, "final_analysis.json"), encoding="utf-8"))
T1    = json.load(open(os.path.join(R, "tier1_kinematic_validation.json"), encoding="utf-8"))
GRF   = json.load(open(os.path.join(R, "grf_validation.json"), encoding="utf-8"))
AUTH  = json.load(open(os.path.join(R, "authoritative_numbers.json"), encoding="utf-8"))
AB07  = AUTH["AB07_physical_correct_params"]   # 修正后: AB07 自带人体测量参数

tl, bg, t3, ct, fl = FINAL["trial_level"], FINAL["baseline_no_gbm"], FINAL["tier3"], FINAL["cross_trial"], FINAL["pooled_frame_level"]
t1 = T1["aggregate"]
# AB07 权威数值来自 authoritative_numbers.json (AB07 自带人体测量参数, 已修正)
a07 = AB07          # 扁平结构: 直接含 rmse_mean / r_mean / icc21_mean 等
g6 = GRF["subjects"]["AB06"]["aggregate"]; g7 = GRF["subjects"]["AB07"]["aggregate"]
a7f = AB07["total_frames"]

def present(pattern, label):
    """在 main.tex 中查找 pattern，返回 (是否找到, 匹配文本)"""
    m = re.search(pattern, TEX)
    return (m is not None, m.group(0) if m else "")

def near(pattern, actual, tol, label, src):
    m = re.search(pattern, TEX)
    if not m:
        return (label, "NOT FOUND", f"{float(actual):g}", "缺失", src)
    num = float(m.group(1).replace(",", ""))
    ok = abs(num - actual) <= tol
    return (label, f"{num:g}", f"{float(actual):g}", "OK" if ok else "不一致", src)

rows = []
# ── 关键数值：论文文本 vs 来源 ──
rows.append(near(r"AB06 \(male, ([\d.]+)~kg, 1\.80~m\)", 74.8, 1, "AB06 weight", "Methods"))
rows.append(near(r"AB07 \(female, ([\d.]+)~kg, 1\.65~m, BMI 20\.2", 55, 1, "AB07 weight", "Methods"))
rows.append(near(r"across 95 level-ground walking trials \(split0\+split1, ([\d,]+) frames", a7f, 1, "AB07 frames", "run_ab07_physical"))
rows.append(near(r"95 / ([\d,]+) & 30\.91", a7f, 1, "Table2 AB07 frames", "authoritative"))
rows.append(near(r"97 trials \(([\d,]+) frames total\)", FINAL["total_frames"], 1, "AB06 frames", "final_analysis"))
rows.append(near(r"97 / ([\d,]+) & 26\.78", FINAL["total_frames"], 1, "Table1 AB06 frames", "final_analysis"))
rows.append(near(r"208 trials \(([\d,]+) frames\)", t1["knee_angle_r"]["n_total_frames"], 1, "Tier1 frames", "tier1"))
rows.append(near(r"RMSE = ([\d.]+)~\$\\pm\$~7\.38~N", tl["rmse_mean_Nm"], 0.006, "Tier2 RMSE", "final_analysis"))
rows.append(near(r"pooled frame-level RMSE = ([\d.]+)~N", fl["rmse_Nm"], 0.06, "pooled RMSE", "final_analysis"))
rows.append(near(r"correlation was \$r = ([\d.]+) \\pm 0\.208\$", tl["pearson_r_mean"], 0.0006, "Tier2 r", "final_analysis"))
rows.append(near(r"baseline \((53\.22)~N\$\\cdot\$m\)", bg["rmse_mean_Nm"], 0.006, "baseline RMSE", "final_analysis"))
rows.append(near(r"\((142\.3) vs\.\\ 75\.9~N", bg["peak_est_mean_Nm"], 0.06, "baseline peak", "final_analysis"))
rows.append(near(r"underestimated them by ([\d.]+)\\%", 100*(1-tl["peak_est_mean_Nm"]/tl["peak_gt_mean_Nm"]), 0.06, "GBM peak under%", "derived"))
rows.append(near(r"\((55\.9) vs\.\\ 75\.9~N", tl["peak_est_mean_Nm"], 0.06, "GBM peak", "final_analysis"))
rows.append(near(r"bias was ([\d.]+)~N", fl["bias_Nm"], 0.006, "pooled bias", "final_analysis"))
rows.append(near(r"per-trial signed bias ([\d.]+)", tl["ba_bias_mean_Nm"], 0.006, "per-trial bias", "final_analysis"))
rows.append(near(r"per-trial absolute bias ([\d.]+)", tl["ba_abs_bias_mean_Nm"], 0.006, "per-trial abs bias", "final_analysis"))
rows.append(near(r"ICC\(2,1\) =~([\d.]+)~\$\\pm\$~0\.147", 0.055, 0.0006, "AB07 ICC(2,1)", "authoritative_numbers"))
rows.append(near(r"Pearson~\$r\$~=~([\d.]+)~\$\\pm\$~0\.225", AB07["r_mean"], 0.0006, "AB07 r", "authoritative"))
rows.append(near(r"AB07's by \$?\+?\$?([\d]+)\\%", 36, 1, "AB07 peak over%", "derived"))
rows.append(near(r"torque of ([\d.]+)~N\$\\cdot\$m/kg", t3["torq_max_quad_Nm"]/74.8, 0.006, "max torque Nm/kg", "derived"))
rows.append(near(r"composite strength index of ([\d.]+)~\$\\pm\$~6\.7", t3["composite_mean"], 0.06, "composite", "final_analysis"))
rows.append(near(r"torque utilisation of ([\d.]+)~\$\\pm\$~8\.5", t3["walking_utilisation_pct_mean"], 0.06, "utilisation", "final_analysis"))
rows.append(near(r"\\times ([\d.]+) = 20\.4", tl["rmse_std_Nm"], 0.006, "MDC SD input", "final_analysis"))
rows.append(near(r"= ([\d.]+)\$~N\$\\cdot\$m, equivalent", 1.96*np.sqrt(2)*tl["rmse_std_Nm"], 0.06, "MDC95", "derived"))
rows.append(near(r"equivalent to ([\d.]+)\\% of the mean", 100*1.96*np.sqrt(2)*tl["rmse_std_Nm"]/tl["peak_gt_mean_Nm"], 0.06, "MDC %peak", "derived"))
rows.append(near(r"ground reaction force \(\$r\$ = ([\d.]+)\)", g6["pooled_pearson_r"], 0.0006, "GRF pooled r", "grf_validation"))
rows.append(near(r"than the ([\d.]+)\\% obtained here", g6["rmse_pct_BW_mean"], 0.06, "GRF RMSE %BW", "grf_validation"))
rows.append(near(r"Pearson~\$r\$ fell from 0\.081 to \$-\$([\d.]+)", 0.049, 0.0006, "transfer r", "authoritative"))
rows.append(near(r"decreased from ([\d.]+) to 0\.226", bg["pearson_r_mean"], 0.0006, "base->GBM r", "final_analysis"))
rows.append(near(r"within-trial ICC\(2,1\) = ([\d.]+) and ([\d.]+)", 0.144, 0.001, "AB06 ICC(2,1)", "authoritative_numbers"))

print("="*112)
print(f"{'数值主张':34s} {'论文':>12s} {'来源':>12s}  {'判定':8s} {'来源文件'}")
print("="*112)
bad = 0
for label, paper, actual, verdict, src in rows:
    mark = "" if verdict == "OK" else "   <<<"
    if verdict != "OK": bad += 1
    print(f"{label:34s} {paper:>12s} {actual:>12s}  {verdict:8s} {src}{mark}")
print("="*112)
print(f"合计 {len(rows)} 条；通过 {len(rows)-bad}；需关注 {bad}")

# ── 残留旧数字扫描 ──
print("\n=== 残留旧数字/错误措辞扫描 ===")
stale = {
    "169,461 / 169461": r"169[,]?461",
    "26.34": r"26\.34",
    "48.0%": r"48\.0\\?%",
    "0.220": r"0\.220",
    "51.0 (peak)": r"51\.0~N",
    "119.1 (AB07 peak)": r"119\.1",
    "no published work": r"no published work",
    "clinically interpretable knee strength": r"clinically interpretable knee strength",
    "muscle strength estimation": r"muscle strength estimation",
    "first pathway": r"first pathway",
    "20--39": r"20--39",
    "[username] placeholder": r"\[username\]",
    "[zenodo-doi] placeholder": r"\[zenodo-doi\]",
}
for name, pat in stale.items():
    n = len(re.findall(pat, TEX))
    print(f"  {name:42s} 出现 {n} 次 {'✅ 已清除' if n==0 else '⚠️ 仍存在'}")
