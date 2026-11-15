#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
add_theory_refs.py — 向 library.bib 添加 6 条理论支撑文献
================================================================================
全部 DOI 已经过 Crossref 注册记录核实 (见 verified_references_emg_free_knee_moment.md)。
措辞注意 (核实者警告):
  * Crossley 2025 未采用 —— 其力矩结果为 null, 仅接触力改善, 不可用于力矩论断
  * Claim 4 采用"任务依赖"的诚实表述, 并保留 Kim 2009 作为已知反例
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
BIB = os.path.join(E, "references", "library.bib")
t = io.open(BIB, encoding="utf-8", newline="").read()

NEW = r"""
%% ── 理论支撑文献 (2026-10 添加, DOI 经 Crossref 核实) ──────────────────────────

@article{crowninshield1981physiologically,
  title   = {A Physiologically Based Criterion of Muscle Force Prediction in
             Locomotion},
  author  = {Crowninshield, Roy D. and Brand, Richard A.},
  journal = {Journal of Biomechanics},
  volume  = {14},
  number  = {11},
  pages   = {793--801},
  year    = {1981},
  doi     = {10.1016/0021-9290(81)90035-X}
}

@article{erdemir2007model,
  title   = {Model-Based Estimation of Muscle Forces Exerted During Movements},
  author  = {Erdemir, Ahmet and McLean, Scott and Herzog, Walter and
             van den Bogert, Antonie J.},
  journal = {Clinical Biomechanics},
  volume  = {22},
  number  = {2},
  pages   = {131--154},
  year    = {2007},
  doi     = {10.1016/j.clinbiomech.2006.09.005}
}

@article{degroote2016indeterminate,
  title   = {Evaluation of Direct Collocation Optimal Control Problem
             Formulations for Solving the Muscle Redundancy Problem},
  author  = {De Groote, Friedl and Kinney, Allison L. and Rao, Anil V. and
             Fregly, Benjamin J.},
  journal = {Annals of Biomedical Engineering},
  volume  = {44},
  number  = {10},
  pages   = {2922--2936},
  year    = {2016},
  doi     = {10.1007/s10439-016-1591-9}
}

@article{sartori2014hybrid,
  title   = {Hybrid Neuromusculoskeletal Modeling to Best Track Joint Moments
             Using a Balance Between Muscle Excitations Derived from
             Electromyograms and Optimization},
  author  = {Sartori, Massimo and Farina, Dario and Lloyd, David G.},
  journal = {Journal of Biomechanics},
  volume  = {47},
  number  = {15},
  pages   = {3613--3621},
  year    = {2014},
  doi     = {10.1016/j.jbiomech.2014.10.009}
}

@article{tanghe2019probabilistic,
  title   = {A Probabilistic Method to Estimate Gait Kinetics in the Absence of
             Ground Reaction Force Measurements},
  author  = {Tanghe, Kevin and Afschrift, Maarten and Jonkers, Ilse and
             De Groote, Friedl and De Schutter, Joris and Aertbeli{\"e}n, Erwin},
  journal = {Journal of Biomechanics},
  volume  = {96},
  pages   = {109327},
  year    = {2019},
  doi     = {10.1016/j.jbiomech.2019.109327}
}

@article{imaninejad2020capacity,
  title   = {The Capacity of Generic Musculoskeletal Simulations to Predict Knee
             Joint Loading Using the {CAMS-Knee} Datasets},
  author  = {Imani Nejad, Zohreh and Khalili, Kaveh and
             Hosseini Nasab, Seyed Hamed and Sch{\"u}tz, Pascal and Damm, Philipp
             and Trepczynski, Adam and Taylor, William R. and Smith, Colin R.},
  journal = {Annals of Biomedical Engineering},
  volume  = {48},
  number  = {4},
  pages   = {1430--1440},
  year    = {2020},
  doi     = {10.1007/s10439-020-02465-5}
}

@article{kim2009assessment,
  title   = {Evaluation of Predicted Knee-Joint Muscle Forces During Gait Using
             an Instrumented Knee Implant},
  author  = {Kim, Hyun K. and Fernandez, Justin W. and Akbarshahi, Massoud and
             Walter, Jonathan P. and Fregly, Benjamin J. and Pandy, Marcus G.},
  journal = {Journal of Orthopaedic Research},
  volume  = {27},
  number  = {10},
  pages   = {1326--1331},
  year    = {2009},
  doi     = {10.1002/jor.20876}
}
"""

if "crowninshield1981physiologically" in t:
    print("[跳过] 理论文献已存在")
else:
    # 插到文件末尾的 %% 标记之前
    marker = "%%\n"
    idx = t.rfind(marker)
    if idx < 0:
        t = t + NEW
    else:
        t = t[:idx] + NEW + "\n" + t[idx:]
    io.open(BIB, "w", encoding="utf-8", newline="").write(t)
    print("[完成] 已添加 7 条文献 (6 条理论 + 1 条反例 Kim 2009)")

# 验证
t2 = io.open(BIB, encoding="utf-8", newline="").read()
keys = re.findall(r"@\w+\{([^,]+),", t2)
print("  bib 条目总数: %d" % len(keys))
for k in ("crowninshield1981physiologically", "erdemir2007model", "degroote2016indeterminate",
          "sartori2014hybrid", "tanghe2019probabilistic", "imaninejad2020capacity",
          "kim2009assessment"):
    print("    %-34s %s" % (k, "OK" if k in keys else "**缺失**"))
