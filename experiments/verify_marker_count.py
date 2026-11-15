#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_marker_count.py — 把 marker 计数落盘（稿件 "28 markers" 的可核验来源）。

背景：稿件 main.tex / supplementary.tex 在独立 IK 复核段落写 "RMS across the 28
markers"，但仓库此前没有落盘的 marker 计数；审计台账里出现的 "66" 是
``MarkerFitter(skel, 66项 markersMap)`` 的 map 项数，口径不同。

本脚本复刻 ``ik_final_verification.py``（生成 results/ik_independent_check.json
的那个脚本）第 26-39 行的标记点选择逻辑，逐项落盘：

  * n_markersMap_total         : of.markersMap 总项数（模型 marker map）
  * n_markers_used             : 通过 body 过滤后真正参与残差的标记点数
                                 = len(pairs)，即 "28 markers" 所指的口径
  * n_markers_skeleton         : skel.getNumMarkers()（骨架自身 <Marker> 定义）
  * n_marker_observations      : trial 0 第一帧 markerObservations 的唯一名称数
  * n_obs_names_in_pairs       : 观测名与 pairs 名的交集数（应为 n_markers_used）

只读 b3d，不写任何数据文件，除 results/marker_count_check.json。

用法（WSL，nimblephysics 只在 WSL venv 里可用）：
    wsl -d Ubuntu -u liu -- /home/liu/venv-b3d/bin/python \
        /mnt/e/muscle/ke9.0/kneeAI-ERAS/experiments/verify_marker_count.py
"""
import json
import os
import sys

import numpy as np
import nimblephysics as nimble


def step(m):
    print(m, flush=True)


TRIAL = int(os.environ.get("TRIAL", "0"))
B3D = (r"E:\muscle\ke9.0\open source data\AB06\AB06_split0.b3d"
       if os.name == "nt" else
       "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d")
OUT = ("/mnt/e/muscle/ke9.0/kneeAI-ERAS/experiments/results/marker_count_check.json"
       if os.name != "nt" else
       r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\marker_count_check.json")

step("b3d: %s" % B3D)
s = nimble.biomechanics.SubjectOnDisk(B3D)
of = s.readOpenSimFile(0, "", True)
skel = of.skeleton
step("skel: dofs=%d bodies=%d" % (skel.getNumDofs(), skel.getNumBodyNodes()))

# ── 与 ik_final_verification.py 完全一致的过滤 ──
bl = {skel.getBodyNode(i).getName(): skel.getBodyNode(i)
      for i in range(skel.getNumBodyNodes())}
mm = {}
for k, v in of.markersMap.items():
    bn = v[0].getName()
    if bn in bl:
        mm[k] = (bl[bn], np.asarray(v[1], dtype=float).reshape(3, 1))
names = list(mm.keys())
pairs = [mm[n] for n in names]

# ── 观测侧计数 ──
n = s.getTrialLength(TRIAL)
fr = s.readFrames(TRIAL, 0, min(n, 2), stride=1, includeSensorData=True,
                  includeProcessingPasses=True)
obs_names = [str(q[0]).strip() for q in fr[0].markerObservations]
obs_unique = sorted(set(obs_names))
inter = sorted(set(obs_unique) & set(names))

res = dict(
    b3d=os.path.basename(B3D),
    trial=TRIAL,
    n_markersMap_total=int(len(of.markersMap)),
    n_markers_used=int(len(pairs)),
    n_markers_skeleton=int(skel.getNumMarkers()),
    n_bodies=int(skel.getNumBodyNodes()),
    n_dofs=int(skel.getNumDofs()),
    n_marker_observations=int(len(obs_unique)),
    n_obs_names_in_pairs=int(len(inter)),
    residual_dims=int(3 * len(pairs)),
    markers_used=sorted(names),
    markers_observed=obs_unique,
    source_script="ik_final_verification.py (lines 26-39); same filter, read-only",
    note=("n_markers_used is the count behind 'RMS across the N markers' in "
          "results/ik_independent_check.json; n_markersMap_total is the full "
          "model marker map (the '66 项 map' figure in the audit ledger refers "
          "to this larger map, not to the residual dimension)."),
)

step("")
step("=" * 78)
step("markersMap 总项数            : %d" % res["n_markersMap_total"])
step("参与残差的标记点数 (len pairs): %d   <- 稿件口径" % res["n_markers_used"])
step("骨架 getNumMarkers()         : %d" % res["n_markers_skeleton"])
step("trial %d 观测唯一名数        : %d" % (TRIAL, res["n_marker_observations"]))
step("观测名 ∩ pairs 名            : %d" % res["n_obs_names_in_pairs"])
step("残差维度 (3 x markers)       : %d" % res["residual_dims"])
step("pairs 名: %s" % ", ".join(sorted(names)))
step("=" * 78)

# 一致性断言：残差用的标记点必须都有观测，否则 ik 里的 target 会取模型位置
assert res["n_obs_names_in_pairs"] == res["n_markers_used"], (
    "obs/pairs mismatch: %d/%d" % (res["n_obs_names_in_pairs"], res["n_markers_used"]))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(res, fh, ensure_ascii=False, indent=1)
step("-> %s" % OUT)
