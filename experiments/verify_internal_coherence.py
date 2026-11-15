"""
内部一致性核查：摘要声明的数字 是否都能在正文找到、且一致？
同时检查摘要/结论中的定性断言是否与 Results 的实际发现相符。
"""
import re, os, json

MF = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
TEX = open(os.path.join(MF, "main.tex"), encoding="utf-8").read()
FINAL = json.load(open(
    r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\final_analysis.json", encoding="utf-8"))

# 切出 abstract / results / discussion / conclusion
def section(name, start_pat, end_pat):
    m = re.search(start_pat, TEX)
    if not m: return ""
    s = m.start()
    m2 = re.search(end_pat, TEX[s+10:])
    return TEX[s: s+10+m2.start()] if m2 else TEX[s:]

abstract = section("abstract", r"\\begin\{abstract\}", r"\\end\{abstract\}")
body     = TEX[len(abstract):]

print("=" * 100)
print("A. 摘要中的数值 —— 是否都能在正文中找到")
print("=" * 100)
# 抽取摘要里的数字（含小数与百分号）
nums = re.findall(r"\d+\.\d+|\d{2,3}(?=\s*\\?%)", abstract)
uniq = []
for n in nums:
    if n not in uniq: uniq.append(n)
print(f"摘要中出现的数值 token 数（去重）: {len(uniq)}\n")
missing = []
for n in uniq:
    in_body = n in body
    tag = "OK " if in_body else "❌ 正文无此数"
    if not in_body: missing.append(n)
    print(f"  {n:>10s}  {tag}")
print(f"\n摘要中未在正文出现的数值: {len(missing)}  {missing if missing else '（无）'}")

print()
print("=" * 100)
print("B. 摘要数值 vs JSON 权威值")
print("=" * 100)
tl, bg, t3, fl, ct = (FINAL["trial_level"], FINAL["baseline_no_gbm"], FINAL["tier3"],
                      FINAL["pooled_frame_level"], FINAL["cross_trial"])
rho = 7.376
checks = [
    ("knee RMSE 0.12", 0.12, 0.1225), ("knee SD 0.11", 0.11, 0.1062),
    ("trial RMSE 26.78", 26.78, tl["rmse_mean_Nm"]), ("RMSE SD 7.38", 7.38, tl["rmse_std_Nm"]),
    ("pooled RMSE 24.53", 24.53, fl["rmse_Nm"]), ("ICC21 0.144", 0.144, 0.1436),
    ("ICC21 SD 0.151", 0.151, 0.1514),
    ("r 0.226", 0.226, tl["pearson_r_mean"]), ("r SD 0.208", 0.208, round(tl["pearson_r_std"], 3)),
    ("improve 49.7", 49.7, bg["gbm_improvement_pct"]), ("base 53.22", 53.22, bg["rmse_mean_Nm"]),
    ("peak 142.3", 142.3, bg["peak_est_mean_Nm"]), ("peak 75.9", 75.9, tl["peak_gt_mean_Nm"]),
    ("peak 55.9", 55.9, tl["peak_est_mean_Nm"]),
    ("over 87%", 87, round(100*(bg["peak_est_mean_Nm"]/tl["peak_gt_mean_Nm"]-1))),
    ("under 26.4%", 26.4, round(100*(1-tl["peak_est_mean_Nm"]/tl["peak_gt_mean_Nm"]), 1)),
    ("bias 1.82", 1.82, fl["bias_Nm"]), ("LoA low -46.1", -46.1, fl["loa_lower"]),
    ("LoA high 49.8", 49.8, fl["loa_upper"]),
    ("pt bias 3.81", 3.81, tl["ba_bias_mean_Nm"]), ("pt SD 15.72", 15.72, tl["ba_bias_std_Nm"]),
    ("abs bias 13.93", 13.93, tl["ba_abs_bias_mean_Nm"]), ("abs SD 8.12", 8.12, tl["ba_abs_bias_std_Nm"]),
    ("ICC21 0.055 (AB07)", 0.055, 0.0550), ("AB07 r 0.081", 0.081, 0.0808),
    ("max 3.20", 3.20, t3["torq_max_quad_Nm"]/74.8), ("composite 42.2", 42.2, t3["composite_mean"]),
    ("composite SD 6.7", 6.7, t3["composite_std"]), ("util 23.5", 23.5, t3["walking_utilisation_pct_mean"]),
    ("util SD 8.5", 8.5, t3["walking_utilisation_pct_std"]), ("GRF r 0.016", 0.016, 0.0156),
    ("MDC 20.4", 20.4, round(1.96*2**0.5*rho, 1)), ("MDC 27%", 27, round(100*1.96*2**0.5*rho/75.9)),
    ("base->GBM 0.283", 0.283, bg["pearson_r_mean"]),
]
bad = 0
for label, claimed, actual in checks:
    # 容差必须按论文的**有效数字**给: 论文把 0.1225 写成 0.12、把 0.1062 写成 0.11,
    # 这是正确的按位取整, 误差可达末位的一半。原先固定用 0.6% 相对容差, 对两位小数
    # 的 0.12 只有 ±0.0007, 会把正常的取整误报为不一致。
    s = repr(float(claimed))
    nd = len(s.split(".")[1]) if "." in s else 0
    tol = max(0.5 * 10 ** (-nd), 0.6 * 10 ** (-nd), 1e-9)
    ok = abs(claimed - actual) <= tol
    if not ok: bad += 1
    print(f"  {label:24s} 论文={claimed:<10g} JSON={actual:<12.4f} "
          f"{'OK' if ok else '❌ 不一致'}  (tol=±{tol:g})")
print(f"\n不一致 {bad} / {len(checks)}")

print()
print("=" * 100)
print("C. 摘要/结论的定性断言 vs Results 实际发现")
print("=" * 100)
qual = [
    ("摘要是否声称临床有效/可解释",
     r"clinically (interpretable|valid|useful|effective)", abstract, "应无此类断言"),
    ("摘要是否声明未用视频",
     r"no video|markerless pose-estimation data were used|not.*evaluated", abstract, "应明确声明"),
    ("摘要是否声明 Tier3 非独立验证",
     r"internal-consistency check rather than an independent", abstract, "应明确声明"),
    ("摘要是否给出 MDC 及其临床含义",
     r"minimal detectable change", abstract, "应给出"),
    ("摘要是否给出负向结论（幅度丢失）",
     r"(did not recover|underestimat)", abstract, "应给出"),
    ("摘要是否提到 GRF 机制",
     r"ground reaction force", abstract, "应给出因果链"),
]
for label, pat, text, expect in qual:
    found = re.search(pat, text, re.I) is not None
    print(f"  {label:34s} {'✔ 有' if found else '✘ 无'}   ({expect})")

print()
print("=" * 100)
print("D. 正文中数值的使用一致性（同一量在不同处是否写法一致）")
print("=" * 100)
pairs = [
    ("Tier1 knee RMSE", r"0\.12~\$\\pm\$~0\.11\^"), ("Tier2 RMSE", r"26\.78"),
    ("baseline RMSE", r"53\.22"), ("improvement", r"49\.7"),
    ("composite", r"42\.2"), ("utilisation", r"23\.5"),
    ("AB07 frames", r"56,297"), ("AB06 frames", r"49,002"),
]
for label, pat in pairs:
    n = len(re.findall(pat, TEX))
    print(f"  {label:18s} 全文出现 {n} 次")
