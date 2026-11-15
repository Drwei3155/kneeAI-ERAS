#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_header_vs_paper.py — 用 b3d 头部核对论文中的受试者与活动标签断言
================================================================================
生成 b3d_header_audit.json 的可读摘要, 并逐条对照三份稿件中的相关陈述。
"""
import io, json, os, re, sys, collections

R = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\b3d_header_audit.json"
d = json.load(io.open(R, encoding="utf-8"))

print("=" * 100)
print("一、受试者人体测量 — 各 b3d 文件头部实测值")
print("=" * 100)
print("%-20s %-7s %-7s %-8s %-5s %-6s %-8s %s" % (
    "文件", "sex", "height", "mass_kg", "age", "trials", "frames", "subject_tag"))
for f in d["files"]:
    if "error" in f:
        print("%-20s ERROR %s" % (f["file"], f["error"])); continue
    print("%-20s %-7s %-7s %-8s %-5s %-6d %-8d %s" % (
        f["file"], f["biological_sex"], f["height_m"], f["mass_kg"], f["age_years"],
        f["num_trials"], f["total_frames"], f["subject_tag"]))

print()
print("=" * 100)
print("二、活动标签 — 各 split 的 trial 名称前缀")
print("=" * 100)
for f in d["files"]:
    if "error" in f:
        continue
    pre = f["name_prefix_counts"]
    lg = sum(v for k, v in pre.items() if k.startswith("levelground"))
    print("%-20s 总 %-4d trial | 平地步行(levelground) %-4d | 其他: %s" % (
        f["file"], f["num_trials"], lg,
        {k: v for k, v in pre.items() if not k.startswith("levelground")} or "无"))

print()
print("=" * 100)
print("三、missing_GRF_reason 构成 (逐帧)")
print("=" * 100)
for f in d["files"]:
    if "error" in f:
        continue
    mg = f["missing_grf_counts"]
    tot = f["missing_grf_total"]
    fr = f["total_frames"]
    print("%-20s 帧数 %-7d missingGRF 帧 %-6d (%.2f%%)  %s" % (
        f["file"], fr, tot, 100.0 * tot / max(1, fr), mg or "无"))

print()
print("=" * 100)
print("四、源链接 (确认数据来源)")
print("=" * 100)
seen = set()
for f in d["files"]:
    h = f.get("href")
    if h and h not in seen:
        seen.add(h)
        print("  %s" % h)

# ── 与稿件对照 ──────────────────────────────────────────────────────────────
print()
print("=" * 100)
print("五、与三份稿件的断言对照")
print("=" * 100)
E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
FILES = {
    "main.tex": os.path.join(E, "main.tex"),
    "main_Chinese.tex": os.path.join(E, "archive", "CJTER_Chinese", "main_Chinese.tex"),
    "main_CJTER.tex": os.path.join(E, "archive", "CJTER_Chinese", "main_CJTER.tex"),
}
txt = {k: io.open(v, encoding="utf-8", newline="").read() for k, v in FILES.items()}

CHECKS = [
    # (说明, 断言片段, 期望出现?)
    ("AB06 男性 male",            "male",                      True),
    ("AB06 74.8 kg",              "74.8",                      True),
    ("AB06 1.80 m",               "1.80",                      True),
    ("AB06 年龄 28 岁",           "28 y",                      None),
    ("AB07 女性 female",          "female",                    None),
    ("AB07 55 kg",                "55~kg",                     None),
    ("AB07 1.65 m",               "1.65",                      None),
]
for label, pat, _ in CHECKS:
    row = []
    for name, t in txt.items():
        n = t.count(pat)
        row.append("%s=%d" % (name.replace(".tex", ""), n))
    print("  %-24s %s" % (label, "  ".join(row)))

print()
print("  --- 关于 AB06 活动标签的陈述 (稿件是否声称标签缺失) ---")
for name, t in txt.items():
    for m in re.finditer(r"[^.]*activity label[^.]*\.", t):
        if "not preserved" in m.group(0) or "not persist" in m.group(0):
            print("  [%s] %s" % (name, re.sub(r"\s+", " ", m.group(0).strip())[:230]))
    for m in re.finditer(r"[^。]*活动标签[^。]*。", t):
        print("  [%s] %s" % (name, re.sub(r"\s+", " ", m.group(0).strip())[:230]))
