#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
grf_validation.py — GRF 估算 vs 实测 GRF 验证 (2026-07-31)
==========================================================
将 BiomechEngine 的 GRF 估算与 AddBiomechanics b3d 文件中记录的实测跑台 GRF 对比。

为什么重要：论文 Discussion 中把 "GRF 为 COM 方法/模板估算、未用测力台验证" 列为局限。
本脚本把这一局限升级为"已验证、误差已知"的组件——直接回应审稿人对 GRF 误差传播的质疑。

数据：AddBiomechanics b3d 文件中的 groundContactWrenchesInRootFrame（仪器跑台实测）。
     与 CSV 提取脚本（extract_all_ab06_trials.py）使用同一读取逻辑，trial 索引一一对应。

运行环境：需要 nimblephysics。Windows venv 中未安装时，本脚本会检测并给出安装指引。
   安装方法：
     1) 在 .venv 中:  .venv\\Scripts\\pip.exe install nimblephysics
     2) 或在 WSL 中:  wsl  →  pip install nimblephysics  →  python experiments/grf_validation.py

输出:
   experiments/results/grf_validation.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

def _resolve_b3d_base():
    """跨平台定位 b3d 数据目录：Windows 用 e:\\..., WSL 用 /mnt/e/..."""
    candidates = [
        Path(r"e:\muscle\ke9.0\open source data"),
        Path("/mnt/e/muscle/ke9.0/open source data"),
    ]
    for c in candidates:
        if c.exists():
            return c
    # 退回当前工作目录搜索
    for c in candidates:
        return c
    return Path("open source data")


B3D_BASE = _resolve_b3d_base()
TRIALS_BASE = PROJECT / "experiments" / "results" / "run_addbiomech"
MODEL_PATH = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
TORQUE_PEAK_THRESH = 150.0
OUT_JSON = PROJECT / "experiments" / "results" / "grf_validation.json"

SUBJECTS = {
    "AB06": {"weight": 74.8, "height": 180.0, "gender": "男"},
    "AB07": {"weight": 55.0, "height": 165.0, "gender": "女"},
}
EVAL_SPLITS = ["split0", "split1"]


def _find_nimblephysics():
    try:
        import nimblephysics
        return nimblephysics, "standard"
    except ImportError:
        pass
    try:
        import nimblephysics_libs._nimblephysics as nimble
        return nimble, "libs"
    except ImportError:
        pass
    src = PROJECT.parent / "nimblephysics-master" / "python"
    if src.exists():
        sys.path.insert(0, str(src))
        try:
            import nimblephysics
            return nimblephysics, f"source:{src}"
        except ImportError:
            pass
    return None, ""


def load_engine():
    """GRF 估算是物理模型（Stage 1-2）的产物，不依赖 GBM 校正，
    因此无需加载 gbm pickle（避免 WSL/Windows sklearn 版本不兼容）。
    """
    from core.biomech_engine import BiomechEngine, BodySegmentParams
    engines = {}
    for subj, info in SUBJECTS.items():
        patient = {**info, "age": 28, "weeks_post_op": 52.0, "surgery_type": "其他"}
        seg = BodySegmentParams(patient)
        engines[subj] = BiomechEngine(seg, position="站立", correction_model=None)
    return engines


def extract_measured_grf(nimble, b3d_path: Path):
    """从 b3d 提取每个 trial 的实测垂直 GRF (N)。返回 {trial_idx: np.ndarray}。

    数据字段：groundContactForceInRootFrame 是"每个接触体(脚)的 3 向量力拼接"，
    表达在根(骨盆)坐标系。处理步骤：
      1) 按每 3 个分量切分每个接触体的力向量 f_body (fx, fy, fz)
      2) 对所有接触体（双脚）求和得到总 GRF 力向量
      3) OpenSim 世界坐标 Y 朝上 → 竖直分量取 fy
    参考: nimblephysics SubjectOnDisk.cpp — groundContactForce 文档。
    """
    subject = nimble.biomechanics.SubjectOnDisk(str(b3d_path))
    n_trials = subject.getNumTrials()
    out = {}
    for t_idx in range(n_trials):
        t_len = subject.getTrialLength(t_idx)
        if t_len < 10:
            continue
        try:
            frames = subject.readFrames(t_idx, 0, t_len, stride=1,
                                        includeSensorData=False,
                                        includeProcessingPasses=True)
        except Exception:
            continue
        grf = []
        for f in frames:
            if not f.processingPasses:
                grf.append(np.nan)
                continue
            last = f.processingPasses[-1]
            try:
                force_flat = last.groundContactForceInRootFrame
            except Exception:
                force_flat = None
            if force_flat is None or len(force_flat) < 3:
                grf.append(np.nan)
                continue
            n_contacts = len(force_flat) // 3
            fx = fy = fz = 0.0
            for c in range(n_contacts):
                fx += force_flat[c * 3 + 0]
                fy += force_flat[c * 3 + 1]
                fz += force_flat[c * 3 + 2]
            grf.append(fy)  # OpenSim: Y 为竖直朝上
        out[t_idx] = np.array(grf)
    return out


def run_engine_grf(subj, engine, kin_file: Path):
    """用引擎估算指定 trial 的 GRF 时间序列。"""
    df_k = pd.read_csv(kin_file)
    if "knee_angle_r" not in df_k.columns:
        return None, None
    dt = float(np.mean(np.diff(df_k["time"]))) if len(df_k) > 1 else 0.005
    fps = 1.0 / max(dt, 0.0001)
    angle = df_k["knee_angle_r"].values.astype(float)
    hip = df_k.get("hip_flexion_r", pd.Series(np.zeros(len(df_k)))).values
    ankle = df_k.get("ankle_angle_r", pd.Series(np.zeros(len(df_k)))).values
    bio = engine.process(angles_deg=angle.tolist(), fps=fps, frame_phases=None,
                         gait_speed_ms=1.2,
                         hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist())
    grf = np.array(bio.get("grf_vertical", []))
    return grf, fps


def main():
    print("=" * 70)
    print("GRF VALIDATION — estimated vs measured (instrumented treadmill)")
    print("=" * 70)

    nimble, source = _find_nimblephysics()
    if nimble is None:
        print("❌ nimblephysics 不可用。")
        print("   GRF 实测数据存储于 .b3d 文件，需要 nimblephysics 读取。")
        print("   安装方式（任选其一）：")
        print("     A) .venv 内:  .venv\\Scripts\\pip.exe install nimblephysics")
        print("     B) WSL:      wsl  &&  pip install nimblephysics")
        print("   安装后重新运行本脚本。")
        sys.exit(1)
    print(f"[OK] nimblephysics: {source}")

    engines = load_engine()
    results = {"subjects": {}}

    for subj, info in SUBJECTS.items():
        subj_out = {"trials": [], "aggregate": {}}
        all_est, all_gt = [], []

        # b3d 文件：AB06/AB06_split0.b3d 等
        for sp in EVAL_SPLITS:
            b3d_path = B3D_BASE / subj / f"{subj}_{sp}.b3d"
            if not b3d_path.exists():
                print(f"  [跳过] {b3d_path} 不存在")
                continue
            print(f"\n[{subj} {sp}] 读取 {b3d_path.name} ...")
            try:
                measured = extract_measured_grf(nimble, b3d_path)
            except Exception as e:
                print(f"  ❌ 提取失败: {e}")
                continue

            # 对应 trial CSV
            trial_root = TRIALS_BASE / f"{subj.lower()}_trials" / f"{subj}_{sp}"
            if not trial_root.exists():
                print(f"  [跳过] 无 CSV 目录 {trial_root}")
                continue

            for t_idx, m_grf in measured.items():
                trial_dir = trial_root / f"trial_{t_idx}"
                kin = trial_dir / f"{subj}_{sp}_kinematics.csv"
                if not kin.exists():
                    continue
                dyn = trial_dir / f"{subj}_{sp}_dynamics.csv"
                try:
                    df_d = pd.read_csv(dyn)
                    gt_tq = -df_d["knee_angle_r"].values.astype(float)
                    if np.max(np.abs(gt_tq)) > TORQUE_PEAK_THRESH:
                        continue
                except Exception:
                    continue
                e_grf, fps = run_engine_grf(subj, engines[subj], kin)
                if e_grf is None or len(e_grf) < 20:
                    continue
                # 对齐
                m = min(len(e_grf), len(m_grf))
                e, g = e_grf[:m], m_grf[:m]
                mk = ~np.isnan(g)
                e, g = e[mk], g[mk]
                if len(e) < 20:
                    continue
                # 过滤无效（摆动相 0 等）
                keep = g > 0
                if np.sum(keep) < 10:
                    continue
                e2, g2 = e[keep], g[keep]

                bw_n = info["weight"] * 9.81
                err = e2 - g2
                rmse_n = float(np.sqrt(np.mean(err ** 2)))
                rmse_pct_bw = float(rmse_n / bw_n * 100)
                peak_est = float(np.max(e2)); peak_gt = float(np.max(g2))
                try:
                    r_wave, p_wave = stats.pearsonr(e2, g2)
                except Exception:
                    r_wave, p_wave = float("nan"), float("nan")
                subj_out["trials"].append({
                    "subject": subj, "split": sp, "trial": t_idx,
                    "n_frames": int(len(e2)),
                    "rmse_N": round(rmse_n, 1),
                    "rmse_pct_BW": round(rmse_pct_bw, 1),
                    "peak_est_N": round(peak_est, 1),
                    "peak_gt_N": round(peak_gt, 1),
                    "peak_ratio_est_to_gt": round(peak_est / peak_gt, 3) if peak_gt > 0 else None,
                    "pearson_r": round(float(r_wave), 4),
                    "grf_method": "template/com",   # 引擎当前无关键点时用模板
                })
                all_est.extend(e2.tolist())
                all_gt.extend(g2.tolist())

        # 汇总
        if len(subj_out["trials"]) > 0:
            arr = subj_out["trials"]
            rmses = np.array([t["rmse_pct_BW"] for t in arr])
            peaks_e = np.array([t["peak_est_N"] for t in arr])
            peaks_g = np.array([t["peak_gt_N"] for t in arr])
            ratios = np.array([t["peak_ratio_est_to_gt"] for t in arr if t["peak_ratio_est_to_gt"]])
            r_vals = np.array([t["pearson_r"] for t in arr if not np.isnan(t["pearson_r"])])
            est_all = np.array(all_est); gt_all = np.array(all_gt)
            bw_n = info["weight"] * 9.81
            subj_out["aggregate"] = {
                "n_trials": len(arr),
                "rmse_pct_BW_mean": round(float(np.mean(rmses)), 1),
                "rmse_pct_BW_std": round(float(np.std(rmses, ddof=1)), 1),
                "peak_est_mean_N": round(float(np.mean(peaks_e)), 1),
                "peak_gt_mean_N": round(float(np.mean(peaks_g)), 1),
                "peak_ratio_mean": round(float(np.mean(ratios)), 3),
                "peak_ratio_std": round(float(np.std(ratios, ddof=1)), 3),
                "pooled_pearson_r": round(float(stats.pearsonr(est_all, gt_all)[0]), 4),
                "pooled_rmse_pct_BW": round(float(np.sqrt(np.mean((est_all - gt_all) ** 2)) / bw_n * 100), 1),
                "n_frames_pooled": int(len(est_all)),
                "body_weight_N": round(bw_n, 1),
            }
            print(f"\n[{subj}] 有效 trial: {subj_out['aggregate']['n_trials']}")
            print(f"  GRF RMSE = {subj_out['aggregate']['rmse_pct_BW_mean']} ± "
                  f"{subj_out['aggregate']['rmse_pct_BW_std']} %BW")
            print(f"  Peak est = {subj_out['aggregate']['peak_est_mean_N']} N, "
                  f"Peak GT = {subj_out['aggregate']['peak_gt_mean_N']} N, "
                  f"ratio = {subj_out['aggregate']['peak_ratio_mean']}")
            print(f"  pooled Pearson r = {subj_out['aggregate']['pooled_pearson_r']}")

        results["subjects"][subj] = subj_out

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n[保存] → {OUT_JSON}")
    print("✅ 完成")


if __name__ == "__main__":
    main()
