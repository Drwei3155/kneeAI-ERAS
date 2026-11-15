# -*- coding: utf-8 -*-
"""
把 5 个新受试者的真实年龄/性别写入评估脚本。

来源与可信度：这两个字段直接读自 b3d 的 SubjectOnDiskHeader
  * 字段 13 = biological_sex
  * 字段 16 = age_years
由 experiments/screen_camargo_splits.py 在下载前读取一次，
下载后由 experiments/_verify_new.py 再读一次，两次完全一致：

  AB09 female 21 | AB10 male 22 | AB11 male 21 | AB12 male 24 | AB13 male 19

提取脚本（extract_all_ab06_trials.py）没有把这两列写进 all_splits_summary.csv
（age 列全为 -1，也没有 gender 列），所以此前评估只能假设 男/28。
性别会改变 torq_max 的截断上限，进而改变 GBM 校正的饱和比例，必须用真值。

本补丁只新增数据与一处取值逻辑，不改动任何物理/统计实现。
"""
import re
import shutil
from pathlib import Path

p = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\evaluate_all_subjects.py")
shutil.copy2(p, p.with_suffix(".py.bak_before_true_demographics"))
src = p.read_text(encoding="utf-8")

# ---- 1. 在 FALLBACK_DEMOGRAPHICS 之后插入真实人口学表 ----
anchor = '''FALLBACK_DEMOGRAPHICS = {
    "AB07": {"mass_kg": 55.0, "height_m": 1.65, "gender": "女",
             "source": "main.tex (paper-reported): female, 55 kg, 1.65 m"},
}
'''
addition = anchor + '''
# ── 新受试者的真实年龄/性别（2026-10-21 直接读自 b3d 头部，两次核实一致）──
# SubjectOnDiskHeader 字段 13 = biological_sex，字段 16 = age_years。
# 提取脚本未写出这两列（all_splits_summary.csv 的 age 恒为 -1），故在此显式记录；
# 它们只影响 torq_max 截断上限与常模百分位，但截断上限决定 GBM 校正的饱和比例。
TRUE_DEMOGRAPHICS = {
    "AB09": {"age": 21, "gender": "女"},
    "AB10": {"age": 22, "gender": "男"},
    "AB11": {"age": 21, "gender": "男"},
    "AB12": {"age": 24, "gender": "男"},
    "AB13": {"age": 19, "gender": "男"},
}
'''
assert src.count(anchor) == 1, "FALLBACK_DEMOGRAPHICS anchor not found uniquely"
src = src.replace(anchor, addition, 1)

# ---- 2. 取值时优先用真实值（CLI 覆盖 > 真值表 > 回退 > 假设）----
old = '''    return {
        "weight": float(w), "height": float(h) * 100.0,
        "age": int(age) if age is not None else ASSUMED_AGE,
        "gender": (gender if gender is not None
                   else fb.get("gender", ASSUMED_GENDER)),
        "weeks_post_op": 52.0, "surgery_type": "其他",
        "anthropometry_source": source,
    }'''
new = '''    td = TRUE_DEMOGRAPHICS.get(subject, {})
    age_val = age if age is not None else td.get("age", ASSUMED_AGE)
    if gender is not None:
        gender_val, demo_src = gender, "cli"
    elif "gender" in td:
        gender_val, demo_src = td["gender"], "b3d header (字段 13/16)"
    else:
        gender_val, demo_src = fb.get("gender", ASSUMED_GENDER), "fallback/assumed"
    return {
        "weight": float(w), "height": float(h) * 100.0,
        "age": int(age_val),
        "gender": gender_val,
        "weeks_post_op": 52.0, "surgery_type": "其他",
        "anthropometry_source": source,
        "demographics_source": demo_src,
    }'''
assert src.count(old) == 1, "make_patient return block not found uniquely"
src = src.replace(old, new, 1)

p.write_text(src, encoding="utf-8")
print("patched OK")
print("  TRUE_DEMOGRAPHICS inserted:", "TRUE_DEMOGRAPHICS" in src)
print("  demographics_source wired:", "demographics_source" in src)
