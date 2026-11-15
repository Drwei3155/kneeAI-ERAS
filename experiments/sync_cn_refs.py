#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_cn_refs.py — 把 7 条理论文献补入中文全文稿 (43 -> 50 条, GB/T 7714 格式)
================================================================================
字段来源: references/library.bib (DOI 均已 Crossref 核实)
插入方式: 按 bibitem 键名字母序插入, 保持与英文 bbl 一致的排序观感
"""
import io, os, re, sys

ZH = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
P = os.path.join(ZH, "main_Chinese.tex")

# GB/T 7714 格式 (与现有 43 条风格一致: 姓+缩写, 3 作者后 et al., 缩写刊名, 年;卷(期):页)
NEW = {
"crowninshield1981physiologically":
 "Crowninshield RD, Brand RA. A physiologically based criterion of muscle force prediction in "
 "locomotion. \\textit{J Biomech}. 1981;14(11):793-801. doi:10.1016/0021-9290(81)90035-X",

"degroote2016indeterminate":
 "De Groote F, Kinney AL, Rao AV, et al. Evaluation of direct collocation optimal control problem "
 "formulations for solving the muscle redundancy problem. \\textit{Ann Biomed Eng}. "
 "2016;44(10):2922-2936. doi:10.1007/s10439-016-1591-9",

"erdemir2007model":
 "Erdemir A, McLean S, Herzog W, et al. Model-based estimation of muscle forces exerted during "
 "movements. \\textit{Clin Biomech}. 2007;22(2):131-154. doi:10.1016/j.clinbiomech.2006.09.005",

"imaninejad2020capacity":
 "Imani Nejad Z, Khalili K, Hosseini Nasab SH, et al. The capacity of generic musculoskeletal "
 "simulations to predict knee joint loading using the CAMS-Knee datasets. \\textit{Ann Biomed Eng}. "
 "2020;48(4):1430-1440. doi:10.1007/s10439-020-02465-5",

"kim2009assessment":
 "Kim HK, Fernandez JW, Akbarshahi M, et al. Evaluation of predicted knee-joint muscle forces during "
 "gait using an instrumented knee implant. \\textit{J Orthop Res}. 2009;27(10):1326-1331. "
 "doi:10.1002/jor.20876",

"sartori2014hybrid":
 "Sartori M, Farina D, Lloyd DG. Hybrid neuromusculoskeletal modeling to best track joint moments "
 "using a balance between muscle excitations derived from electromyograms and optimization. "
 "\\textit{J Biomech}. 2014;47(15):3613-3621. doi:10.1016/j.jbiomech.2014.10.009",

"tanghe2019probabilistic":
 "Tanghe K, Afschrift M, Jonkers I, et al. A probabilistic method to estimate gait kinetics in the "
 "absence of ground reaction force measurements. \\textit{J Biomech}. 2019;96:109327. "
 "doi:10.1016/j.jbiomech.2019.109327",
}

t = io.open(P, encoding="utf-8", newline="").read()

if "crowninshield1981physiologically" in t:
    print("[跳过] 已存在")
    sys.exit(0)

# 解析现有 bibitem 顺序
parts = re.split(r"(\\bibitem\{[^}]*\})", t)
items = []   # (key, full_block)
i = 1
while i < len(parts) - 1:
    key = re.match(r"\\bibitem\{([^}]*)\}", parts[i]).group(1)
    items.append((key, parts[i] + parts[i + 1]))
    i += 2
order = [k for k, _ in items]
print("现有 %d 条" % len(order))

added = 0
for key, text in NEW.items():
    if key in order:
        continue
    block = "\\bibitem{%s} %s\n\n" % (key, text)
    # 找第一个字母序大于 key 的现有条目, 插到它前面
    target = None
    for k in order:
        if k > key:
            target = k
            break
    if target is None:
        # 追加到末尾
        end = t.rfind("\\end{thebibliography}")
        t = t[:end] + block + t[end:]
    else:
        idx = t.find("\\bibitem{%s}" % target)
        t = t[:idx] + block + t[idx:]
    order.append(key)
    order.sort()
    added += 1

io.open(P, "w", encoding="utf-8", newline="").write(t)
print("新增 %d 条" % added)

# 验证
t2 = io.open(P, encoding="utf-8", newline="").read()
keys = re.findall(r"\\bibitem\{([^}]*)\}", t2)
print("现在 %d 条 bibitem" % len(keys))
for k in NEW:
    print("  %-34s %s" % (k, "OK" if k in keys else "**缺失**"))
