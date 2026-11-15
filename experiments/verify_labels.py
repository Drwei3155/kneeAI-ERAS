"""verify_labels.py — 全面核验 label / ref 一致性 (转义正确版)。"""
import io, re
from collections import Counter

p = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(p, encoding="utf-8").read()

labels = re.findall(r"\\label\{([^}]*)\}", t)
refs = re.findall(r"\\ref\{([^}]*)\}", t)
cnt = Counter(labels)

print("=" * 70)
print("label / ref 一致性核验")
print("=" * 70)
print(f"  label 总数 {len(labels)} (唯一 {len(set(labels))})")
print(f"  ref   总数 {len(refs)}  (唯一 {len(set(refs))})")
print()

dup = {k: v for k, v in cnt.items() if v > 1}
print(f"  重复定义       : {dup if dup else '无'}")

unused = sorted(set(labels) - set(refs))
print(f"  定义但未引用   : {unused if unused else '无'}")

missing = sorted(set(refs) - set(labels))
print(f"  引用但未定义   : {missing if missing else '无'}")

# 硬编码 Section 引用
hard = sorted(set(re.findall(r"Section~(\d+(?:\.\d+)?)", t)))
print(f"  硬编码 Section~N.M : {hard if hard else '无'}")

# 表格/图引用
tab_l = sorted(re.findall(r"\\label\{(tab:[^}]*)\}", t))
fig_l = sorted(re.findall(r"\\label\{(fig:[^}]*)\}", t))
tab_r = sorted(set(re.findall(r"\\ref\{(tab:[^}]*)\}", t)))
fig_r = sorted(set(re.findall(r"\\ref\{(fig:[^}]*)\}", t)))
print()
print(f"  表格 label {len(tab_l)}: {tab_l}")
print(f"  表格被引   {len(tab_r)}: {tab_r}")
print(f"    未被引用: {sorted(set(tab_l)-set(tab_r)) or '无'}")
print(f"  图 label {len(fig_l)}")
print(f"  图被引   {len(fig_r)}")
print(f"    未被引用: {sorted(set(fig_l)-set(fig_r)) or '无'}")
print(f"    引用但无 label: {sorted(set(fig_r)-set(fig_l)) or '无'}")
