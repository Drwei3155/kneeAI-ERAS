#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scan_all_b3d.py — 批量解析 AB06/AB07 全部 b3d 头部, 输出 JSON 供核对
================================================================================
核对三项此前无法验证的内容:
  (1) 受试者人体测量 (sex / height / mass / age)
  (2) 活动标签 (trial 名称前缀 / trial_type / detected_trial_feature)
  (3) missing_GRF_reason 构成 (AB06 与 AB07 过滤是否一致)
"""
import io, json, os, sys, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_b3d_header import (read_header, f_str, f_int, f_double, f_repeated_str,
                             f_repeated_int, f_submsgs, TRIAL_TYPE, DETECTED,
                             MISSING_GRF, DATA_QUALITY)

ROOT = r"E:\muscle\ke9.0\open source data"
OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\b3d_header_audit.json"

files = []
for sub in ("AB06", "AB07"):
    d = os.path.join(ROOT, sub)
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.lower().endswith(".b3d"):
                files.append(os.path.join(d, fn))

report = {"generated_from": ROOT, "files": []}
print("=" * 100)
print("b3d 头部核对 — 共 %d 个文件" % len(files))
print("=" * 100)

for p in files:
    base = os.path.basename(p)
    entry = {"file": base}
    try:
        msg, hsize = read_header(p)
    except Exception as e:
        entry["error"] = str(e)
        print("%-24s 解析失败: %s" % (base, e))
        report["files"].append(entry)
        continue

    entry.update({
        "header_bytes": hsize,
        "version": f_int(msg, 10),
        "num_dofs": f_int(msg, 1),
        "biological_sex": f_str(msg, 13),
        "height_m": f_double(msg, 14),
        "mass_kg": f_double(msg, 15),
        "age_years": f_int(msg, 16),
        "data_quality": DATA_QUALITY.get(f_int(msg, 25), f_int(msg, 25)),
        "subject_tag": f_repeated_str(msg, 23),
        "href": f_str(msg, 11),
        "notes": f_str(msg, 12),
    })

    headers = f_submsgs(msg, 9)
    entry["num_trials"] = len(headers)
    names, tt, det, tags = [], collections.Counter(), collections.Counter(), collections.Counter()
    frames = 0
    miss = collections.Counter()
    for h in headers:
        names.append(f_str(h, 1))
        tt[TRIAL_TYPE.get(f_int(h, 17), str(f_int(h, 17)))] += 1
        for d in f_repeated_int(h, 18):
            det[DETECTED.get(d, str(d))] += 1
        for tg in f_repeated_str(h, 6):
            tags[tg] += 1
        frames += f_int(h, 3) or 0
        for r in f_repeated_int(h, 2):
            miss[MISSING_GRF.get(r, str(r))] += 1
    entry["total_frames"] = frames
    entry["trial_type_counts"] = dict(tt)
    entry["detected_feature_counts"] = dict(det)
    entry["trial_tag_counts"] = dict(tags)
    entry["missing_grf_counts"] = dict(miss)
    entry["missing_grf_total"] = sum(miss.values())
    # 名称前缀 (去数字, 归纳活动类别)
    prefixes = collections.Counter()
    for nm in names:
        if not nm:
            prefixes["<无名称>"] += 1
            continue
        pre = nm.split("_")
        pre = "_".join(pre[:2]) if len(pre) >= 2 else nm
        prefixes[pre] += 1
    entry["name_prefix_counts"] = dict(prefixes)
    entry["sample_names"] = names[:6]
    report["files"].append(entry)

    print("\n%-22s sex=%-7s H=%-5s m=%-6s age=%-4s trials=%-4d frames=%-7d 标签=%s" % (
        base, entry["biological_sex"], entry["height_m"], entry["mass_kg"],
        entry["age_years"], entry["num_trials"], entry["total_frames"],
        entry["subject_tag"] or "无"))
    print("    名称前缀   : %s" % dict(prefixes))
    print("    trial_type : %s" % dict(tt))
    print("    missingGRF : 总计 %d 帧; %s" % (entry["missing_grf_total"], dict(miss)))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(report, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n" + "=" * 100)
print("已写出 -> %s" % OUT)
