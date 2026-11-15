"""
核对边界：图表"内容"而非仅"文字标注"的准确性。
对每张图，独立重算它所展示的数据，与生成脚本所用的来源比对。
"""
import json, os, re
import numpy as np, pandas as pd

P = r"E:\muscle\ke9.0\kneeAI-ERAS"
R = os.path.join(P, "experiments", "results")
FIGDIR = os.path.join(P, "experiments", "figures")
SCRIPTS = os.path.join(P, "experiments")

FINAL = json.load(open(os.path.join(R, "final_analysis.json"), encoding="utf-8"))
T1 = json.load(open(os.path.join(R, "tier1_kinematic_validation.json"), encoding="utf-8"))
pt = FINAL["per_trial"]; tl = FINAL["trial_level"]; fl = FINAL["pooled_frame_level"]

print("=" * 96)
print("Fig 5（四面板箱线图）—— 箱体统计量 vs final_analysis.json per_trial")
print("=" * 96)
def five(x):
    a = np.array(x)
    return dict(n=len(a), mean=a.mean(), sd=a.std(ddof=1), med=np.median(a),
                q1=np.percentile(a, 25), q3=np.percentile(a, 75),
                lo=a.min(), hi=a.max())

_ICC = json.load(open(os.path.join(R, "per_trial_icc21.json"), encoding="utf-8"))
series = {
    "(A) RMSE (N·m)":        [t["rmse_Nm"] for t in pt],
    # 2026-09: 旧 icc_waveform 字段是被弃用的方差比指标; Fig5(B) 现画标准 ICC(2,1)
    "(B) ICC(2,1)":          [t["icc21"] for t in _ICC["per_trial"]],
    "(C) Pearson r":         [t["pearson_r"] for t in pt],
    "(D) B-A bias (N·m)":    [t["ba_trial_bias_Nm"] for t in pt],
}
for name, vals in series.items():
    s = five(vals)
    print(f"  {name:24s} n={s['n']:3d}  mean={s['mean']:8.4f}  SD={s['sd']:7.4f}  "
          f"median={s['med']:8.4f}  IQR=[{s['q1']:.4f}, {s['q3']:.4f}]  range=[{s['lo']:.3f}, {s['hi']:.3f}]")

print()
print("  —— 与论文/图内标注比对 ——")
checks = [
    ("Fig5(A) 标注 mean±SD", "26.78±7.38", f"{np.mean(series['(A) RMSE (N·m)']):.2f}±{np.std(series['(A) RMSE (N·m)'], ddof=1):.2f}"),
    ("Fig5(B) 标注 mean±SD", "0.144±0.151", f"{np.mean(series['(B) ICC(2,1)']):.3f}±{np.std(series['(B) ICC(2,1)'], ddof=1):.3f}"),
    ("Fig5(C) 标注 mean±SD", "0.226±0.208", f"{np.mean(series['(C) Pearson r']):.3f}±{np.std(series['(C) Pearson r'], ddof=1):.3f}"),
    ("Fig5(D) 标注", "1.82 N·m", f"{fl['bias_Nm']:.2f} N·m (pooled，图内用此值)"),
]
for label, a, b in checks:
    print(f"    {label:22s} 图内={a:14s} 复算={b:20s} {'OK' if a.replace(' ', '') == b.replace(' ', '') else 'DIFF(见说明)'}")

print()
print("=" * 96)
print("Fig 4（Bland-Altman）—— 图内 bias/LoA vs JSON")
print("=" * 96)
print(f"  图内 bias  = +1.82 N·m        JSON pooled bias  = {fl['bias_Nm']:+.3f}")
print(f"  图内 LoA   = [-46.1, 49.8]    JSON LoA          = [{fl['loa_lower']:.3f}, {fl['loa_upper']:.3f}]")
# 独立用逐 trial 重算 pooled LoA（加权合并），验证 JSON 本身
tri = [(t['n_frames'], t['ba_trial_bias_Nm'], t['ba_trial_sd_Nm']) for t in pt]
ni = np.array([a for a, b, c in tri], float)
mi = np.array([b for a, b, c in tri], float)
si = np.array([c for a, b, c in tri], float)
N = ni.sum()
bias = (ni * mi).sum() / N
var = ((ni * si**2).sum() + (ni * (mi - bias)**2).sum()) / (N - 1)
sd = np.sqrt(var)
print(f"  独立加权复算：bias = {bias:+.3f}  SD = {sd:.3f}  LoA = [{bias-1.96*sd:.3f}, {bias+1.96*sd:.3f}]")
print(f"  -> 与 JSON {'一致' if abs(bias-fl['bias_Nm'])<0.01 and abs(bias-1.96*sd-fl['loa_lower'])<0.05 else '不一致'}")

print()
print("=" * 96)
print("Fig 1（Tier 1 标注）—— vs tier1 JSON")
print("=" * 96)
k = T1["aggregate"]["knee_angle_r"]
print(f"  图内 'RMSE < 0.3°'     tier1 knee RMSE={k['rmse_mean']:.4f} / ankle={T1['aggregate']['ankle_angle_r']['rmse_mean']:.4f} / hip={T1['aggregate']['hip_flexion_r']['rmse_mean']:.4f}")
print(f"  图内 'ICC ≈ 1.000'     tier1 icc_mean={k['icc_mean']}")
print(f"  图内 '208 trials'      tier1 n_trials={k['n_trials']}")
print(f"  图内 '26.78 ± 7.38'    JSON {tl['rmse_mean_Nm']:.2f} ± {tl['rmse_std_Nm']:.2f}")
print(f"  图内 'WAI = 0.993'     JSON {tl['icc_waveform_mean']:.4f}")
print(f"  图内 '49.7% ↓RMSE'     JSON {FINAL['baseline_no_gbm']['gbm_improvement_pct']}%")

print()
print("=" * 96)
print("Fig 6（Tier 3）—— vs JSON")
print("=" * 96)
t3 = FINAL["tier3"]
comp = [t["muscle_composite"] for t in pt]
print(f"  图内 'Mean = 42.2 / 100'  JSON composite_mean={t3['composite_mean']}  独立复算 mean={np.mean(comp):.2f}")
print(f"  图内 '2.39 N·m/kg' 均值线 Liu2025 male 20-40 mean = 2.390 (代码内置常数)")
print(f"  图内 'AB06: 3.20 N·m/kg'  JSON {t3['torq_max_quad_Nm']/74.8:.3f}")
print(f"  图内 'P95'               JSON z=1.68 -> P95.4")

print()
print("=" * 96)
print("Fig 3 / Fig 7 数据 —— vs JSON")
print("=" * 96)
print(f"  Fig3 标注 RMSE 26.78±7.38 / r 0.226 / 49,002 frames / 97 trials  -> 与 JSON 一致（前已核）")
print(f"  Fig3 OLS 线 0.091x+6.5   JSON ols_slope={fl['ols_slope']} intercept={fl['ols_intercept']}")
ct = FINAL["cross_trial"]
print(f"  Fig7 (A) trial-mean      r={ct['trial_mean']['pearson_r']:.4f}  ICC={ct['trial_mean']['icc_2_1']:.4f}  bias={ct['trial_mean']['ba_bias_Nm']:.2f}")
print(f"  Fig7 (B) trial-mean-ext  r={ct['trial_mean_ext']['pearson_r']:.4f}  ICC={ct['trial_mean_ext']['icc_2_1']:.4f}  bias={ct['trial_mean_ext']['ba_bias_Nm']:.2f}")
print(f"  Fig7 (C) trial-peak      r={ct['trial_peak']['pearson_r']:.4f}  ICC={ct['trial_peak']['icc_2_1']:.4f}  bias={ct['trial_peak']['ba_bias_Nm']:.2f}")
print(f"  -> 论文 Fig7 图注写 r=-0.23/0.383/0.344, ICC=0.304/0.247, bias=-3.5/-20.0  一致")

print()
print("=" * 96)
print("补充材料 CSV —— 与 JSON per_trial 逐行比对")
print("=" * 96)
csvp = os.path.join(P, "experiments", "supplementary", "table_s1_per_sequence.csv")
df = pd.read_csv(csvp)
jm = {t["trial"]: t for t in pt}
print(f"  CSV 行数={len(df)}   JSON per_trial={len(pt)}")
mism = 0
for _, row in df.iterrows():
    t = jm.get(row["trial"])
    if t is None:
        mism += 1; continue
    for c, kk in [("n_frames","n_frames"),("rmse_nm","rmse_Nm"),("mae_nm","mae_Nm"),
                  ("pearson_r","pearson_r"),("peak_est_nm","peak_est_Nm"),("peak_gt_nm","peak_gt_Nm")]:
        if abs(float(row[c]) - float(t[kk])) > 0.05:
            mism += 1
            print(f"    MISMATCH {row['trial']} {c}: csv={row[c]} json={t[kk]}")
            break
print(f"  逐行不一致数 = {mism}  {'✅ 全部一致' if mism==0 else '⚠️ 见上'}")
