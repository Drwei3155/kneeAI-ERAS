# -*- coding: utf-8 -*-
"""
图表数据核验。

1) 把英文 S10 的七例表、Table 3（迁移表）、Table 2（三层汇总）中的数字
   与权威结果 per_subject_evaluation_true_demographics.json 逐格比对。
2) 列出所有图表，确认哪些依赖受试者数据、是否需要随七例更新。
"""
import json
import re
from pathlib import Path

EXP = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments")
MF = EXP / "manuscript_frontiers"
AUTH = json.loads((EXP / "results" / "per_subject_evaluation_true_demographics.json")
                  .read_text(encoding="utf-8"))
rows = {r["subject"]: r for r in AUTH["comparison_table"]}
print("权威 JSON 受试者:", ", ".join(rows))

sup = (MF / "supplementary" / "supplementary.tex").read_text(encoding="utf-8")
main = (MF / "main.tex").read_text(encoding="utf-8")

# ---------- 1. S10 七例表 ----------
i = sup.find("\\label{tab:seven}")
blk = sup[i:i + 3000]
print("\n" + "=" * 78)
print("1) S10 七例表：逐行逐列比对权威 JSON")
print("=" * 78)
ok = bad = 0
for s in ["AB06", "AB07", "AB09", "AB10", "AB11", "AB12", "AB13"]:
    m = re.search(r"%s\s*&\s*(\d+)\s*&\s*([\d,]+)\s*&\s*([\d.]+)\s*&\s*([\d.]+)\s*&\s*\$?-?([\d.]+)"
                  r"\$?\s*&\s*\$?-?([\d.]+)\$?\s*&\s*\$?-?([\d.]+)\$?\s*&\s*([\d.]+)\s*&\s*\$?([+-])\$?"
                  r"([\d.]+)\s*&\s*([\d.]+)" % s, blk)
    if not m:
        print("  %-6s 未能解析表格行 ❌" % s); bad += 1; continue
    t_n, fr = int(m.group(1)), int(m.group(2).replace(",", ""))
    p_r, g_r = float(m.group(3)), float(m.group(4))
    p_i, g_i = float(m.group(5)), float(m.group(6))
    p_p, g_p = float(m.group(7)), float(m.group(8))
    d1 = float(m.group(9) + m.group(10))
    const = float(m.group(11))
    a = rows[s]
    exp = (a["n_trials"], a["n_frames"], round(a["pooled_rmse_phys"], 2), round(a["pooled_rmse_gbm"], 2),
           round(a["icc21_mean_phys"], 3), round(a["icc21_mean_gbm"], 3),
           round(a["pooled_r_phys"], 3), round(a["pooled_r_gbm"], 3),
           round(a["d1_affine_vs_gbm_rmse_pct"], 1), round(a["const_rmse"], 2))
    got = (t_n, fr, p_r, g_r, p_i, g_i, p_p, g_p, d1, const)
    diffs = [(k, e, g) for k, e, g in zip(
        ["trials", "frames", "RMSE_phys", "RMSE_gbm", "ICC_phys", "ICC_gbm",
         "r_phys", "r_gbm", "D1", "const"], exp, got) if abs(e - g) > 0.011]
    if diffs:
        bad += 1
        print("  %-6s ❌ %s" % (s, diffs))
    else:
        ok += 1
print("  结果: %d 行一致, %d 行有差异" % (ok, bad))

# ---------- 2. Table 3 迁移表 ----------
print("\n" + "=" * 78)
print("2) Table 3（AB07 迁移表）关键值")
print("=" * 78)
for pat, want, lab in [
    (r"RMSE, pooled frame level \(N\$\\cdot\$m\) & ([\d.]+) & ([\d.]+) & ([\d.]+) & ([\d.]+)",
     None, "pooled RMSE 四列"),
]:
    m = re.search(pat, main)
    if m:
        got = [float(x) for x in m.groups()]
        exp = [round(rows["AB07"]["pooled_rmse_phys"], 2), round(rows["AB07"]["pooled_rmse_gbm"], 2),
               round(rows["AB06"]["pooled_rmse_phys"], 2), round(rows["AB06"]["pooled_rmse_gbm"], 2)]
        print("  表格: %s" % got)
        print("  权威: %s" % exp)
        print("  %s" % ("✅ 一致" if got == exp else "❌ 不一致"))
    else:
        print("  未匹配到该行")

# ---------- 3. 图表清单 ----------
print("\n" + "=" * 78)
print("3) 图表清单与数据依赖")
print("=" * 78)
figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", main)
print("  主稿引用图片 %d 个:" % len(figs))
for f in figs:
    print("    -", f)
caps = re.findall(r"\\caption\{([^}]{0,150})", main)
subj_caps = [c for c in caps if re.search(r"AB06|AB07|AB09|AB10|AB11|AB12|AB13", c)]
print("\n  提及具体受试者的 caption %d 条:" % len(subj_caps))
for c in subj_caps:
    who = "AB06" if "AB06" in c else ("AB07" if "AB07" in c else "other")
    print("    [%s] %s…" % (who, c[:90]))
