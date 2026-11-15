#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_kinematics_extraction.py — 用 nimblephysics 直读 b3d 核对 kinematics.csv
(纯标准库读 CSV, 不依赖 pandas)
"""
import io, os, re, sys, json
import numpy as np

WIN = os.name == "nt"
def _p(p):
    if WIN: return p
    m = re.match(r"^([A-Za-z]):\\(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p

ROOT = _p(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials")
B3D = _p(r"E:\muscle\ke9.0\open source data\AB06")
OUT = _p(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\kinematics_extraction_check.json")

import nimblephysics as nimble

DOF = ["pelvis_tilt", "pelvis_list", "pelvis_rotation", "pelvis_tx", "pelvis_ty", "pelvis_tz",
       "hip_flexion_r", "hip_adduction_r", "hip_rotation_r", "knee_angle_r", "ankle_angle_r",
       "subtalar_angle_r", "mtp_angle_r", "hip_flexion_l", "hip_adduction_l", "hip_rotation_l",
       "knee_angle_l", "ankle_angle_l", "subtalar_angle_l", "mtp_angle_l", "lumbar_extension",
       "lumbar_bending", "lumbar_rotation"]


def read_csv(path):
    with io.open(path, encoding="utf-8") as fh:
        hdr = fh.readline().strip().split(",")
        cols = {h: [] for h in hdr}
        for line in fh:
            p = line.strip().split(",")
            if len(p) != len(hdr):
                continue
            for h, x in zip(hdr, p):
                try:
                    cols[h].append(float(x))
                except ValueError:
                    cols[h].append(float("nan"))
    return hdr, {k: np.array(v) for k, v in cols.items()}


CHECKS = [("AB06_split0", "trial_0", 0), ("AB06_split0", "trial_12", 12),
          ("AB06_split1", "trial_0", 0), ("AB06_split1", "trial_20", 20)]

print("=" * 96)
print("一、b3d 直读 pos vs kinematics.csv 逐帧核对")
print("=" * 96)
res = []
for split, tname, tidx in CHECKS:
    tdir = os.path.join(ROOT, split, tname)
    kf = next((f for f in os.listdir(tdir) if f.endswith("_kinematics.csv")), None)
    if not kf:
        print("  跳过 %s/%s" % (split, tname)); continue
    hdr, cols = read_csv(os.path.join(tdir, kf))

    subj = nimble.biomechanics.SubjectOnDisk(os.path.join(B3D, split + ".b3d"))
    n = subj.getTrialLength(tidx)
    ndof = subj.getNumDofs()
    frames = subj.readFrames(tidx, 0, n, stride=1,
                             includeSensorData=False, includeProcessingPasses=True)
    npasses = subj.getTrialNumProcessingPasses(tidx)

    print("\n  %s/%s  (b3d trial %d, %d 帧, %d passes, %d DOF)"
          % (split, tname, tidx, n, npasses, ndof))
    print("    CSV 行数 %d ; 列数 %d" % (len(cols.get("time", [])), len(hdr)))

    diffs = {}
    for j, name in enumerate(DOF):
        if name not in cols or j >= ndof:
            continue
        b3d_deg = np.degrees(np.array([fr.processingPasses[0].pos[j] for fr in frames]))
        csv_v = cols[name]
        m = min(len(csv_v), len(b3d_deg))
        if m == 0:
            continue
        withnan = np.isnan(csv_v[:m])
        d = np.abs(csv_v[:m] - b3d_deg[:m])
        d = d[~withnan]
        diffs[name] = float(np.max(d)) if len(d) else 0.0
    if diffs:
        mx = max(diffs.values())
        bad = {k: v for k, v in diffs.items() if v > 1e-9}
        print("    逐帧最大差(全部 DOF) = %.3e" % mx)
        print("    完全一致 DOF: %d / %d" % (len(diffs) - len(bad), len(diffs)))
        for k, v in sorted(bad.items(), key=lambda x: -x[1])[:6]:
            print("      不一致 %-22s 最大差 %.6f" % (k, v))
    res.append(dict(split=split, trial=tname, n_csv=len(cols.get("time", [])),
                    n_b3d=n, n_cols=len(hdr),
                    max_diff=float(max(diffs.values())) if diffs else None,
                    n_checked=len(diffs),
                    n_mismatch=len([v for v in diffs.values() if v > 1e-9])))

print()
print("=" * 96)
print("二、结构性核验 (split0+1 全部 trial)")
print("=" * 96)
need = ["knee_angle_r", "ankle_angle_r", "hip_flexion_r"]
n_pair_ok = n_pair_bad = n_cols_ok = n_cols_bad = 0
rng = {j: [1e9, -1e9] for j in need}
colcount = {}
for sp in ("AB06_split0", "AB06_split1"):
    spd = os.path.join(ROOT, sp)
    for td in sorted(os.listdir(spd)):
        f = os.path.join(spd, td)
        if not os.path.isdir(f):
            continue
        kf = next((x for x in os.listdir(f) if x.endswith("_kinematics.csv")), None)
        df = next((x for x in os.listdir(f) if x.endswith("_dynamics.csv")), None)
        if not kf or not df:
            continue
        hk, ck = read_csv(os.path.join(f, kf))
        hd, cd = read_csv(os.path.join(f, df))
        nk = len(ck.get("time", []))
        nd = len(cd.get("time", []))
        if nk == nd:
            n_pair_ok += 1
        else:
            n_pair_bad += 1
        colcount[len(hk)] = colcount.get(len(hk), 0) + 1
        if all(j in ck for j in need):
            n_cols_ok += 1
        else:
            n_cols_bad += 1
        for j in need:
            v = ck.get(j)
            if v is None:
                continue
            v = v[~np.isnan(v)]
            if len(v):
                rng[j][0] = min(rng[j][0], float(np.min(v)))
                rng[j][1] = max(rng[j][1], float(np.max(v)))

print("  kinematics/dynamics 帧数一致: %d ; 不一致: %d" % (n_pair_ok, n_pair_bad))
print("  含膝/踝/髋三列: %d ; 缺失: %d" % (n_cols_ok, n_cols_bad))
print("  kinematics 列数分布: %s" % colcount)
PHYS = {"knee_angle_r": (-20, 90), "ankle_angle_r": (-60, 40), "hip_flexion_r": (-40, 140)}
print("  关节角实测范围 (度) vs 生理参考:")
allok = True
for j in need:
    lo, hi = rng[j]
    plo, phi = PHYS[j]
    ok = (lo >= plo) and (hi <= phi)
    if not ok:
        allok = False
    print("    %-16s [%8.2f, %8.2f]   [%d, %d]   %s" % (j, lo, hi, plo, phi,
                                                       "OK" if ok else "!! 超范围"))

json.dump({"extraction_checks": res,
           "structure": {"frame_pair_ok": n_pair_ok, "frame_pair_bad": n_pair_bad,
                         "cols_ok": n_cols_ok, "cols_bad": n_cols_bad,
                         "col_count_dist": {str(k): v for k, v in colcount.items()},
                         "ranges_deg": {k: v for k, v in rng.items()},
                         "ranges_physiological_ok": allok}},
          io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n-> %s" % OUT)
