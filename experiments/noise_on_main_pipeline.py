#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""noise_on_main_pipeline.py — 噪声敏感性分析（完全复用主分析管线）
====================================================================

目的
----
在**不重新实现任何物理/统计逻辑**的前提下，评估膝关节角度上的高斯噪声对
力矩估计精度的影响。所有单 trial 处理与指标计算全部调用
`experiments/run_final_analysis.py` 中的 `process_one_trial()`，受试者参数、
引擎构造、trial 枚举、峰值过滤、帧级掩码、RMSE 口径均与主分析逐字一致。

为什么需要重写
--------------
旧脚本 `experiments/sensitivity_noise.py` 是独立实现，至少存在以下差异：
  1) 未向 `engine.process()` 传 `hip_angles_deg` / `ankle_angles_deg`，
     导致 GBM 校正特征中的 hip/ankle 两列恒为 0（主分析传入真实值）；
  2) 未剔除 GT==0 的帧（主分析 `gt != 0`），帧集合不同；
  3) 在送进引擎前先按 GT 长度截断并剔除 NaN 角度（主分析不预处理角度）；
  4) 自己实现 RMSE/汇总，未走主分析代码路径。
因此其 σ=0 基线（30.23 N·m）与主分析（26.78 N·m）不可比。

本脚本的实现方式
----------------
`process_one_trial(kin_file, engine, return_arrays=True)` 从磁盘读取
`*_kinematics.csv` 与同名 `*_dynamics.csv`（路径由文件名推导）。为了复用该
函数而不修改它，本脚本：
  * σ=0：直接把**原始** kinematics 文件传入 `process_one_trial`（零拷贝、零改动）；
  * σ>0：在 `experiments/results/noise_on_main_pipeline_tmp/sigma_<σ>/<split>/<trial>/`
    下镜像目录结构，写入仅替换 `knee_angle_r` 一列的 kinematics CSV，
    `*_dynamics.csv` 以硬链接（失败则复制）放入同一目录，然后把该文件传给
    `process_one_trial`。
    替换采用**逐行字节级改写**：除 `knee_angle_r` 字段外，其余所有字段保留原始
    文本，从而保证 hip/ankle/time 等列与主分析逐位相同（避免 CSV 往返造成
    1 ULP 漂移，进而可能翻转 GBM 分裂阈值）。

噪声模型（可复现）
------------------
  SEED = 42，`np.random.seed(42)`；
  对排序后第 i 个 trial（i 为 split0+1 全部 kinematics 文件中的 0 基下标）：
      rng_i = np.random.default_rng([SEED, i])
      u_i   = rng_i.standard_normal(n_rows)          # 标准正态单位噪声，逐 trial 固定
      angle_noisy(σ) = angle + σ * u_i
  即**同一组单位噪声实现按 σ 线性缩放**（σ=1 的噪声包含于 σ=5），
  σ=0 为不加噪声。噪声只加在 `knee_angle_r`（单位：度）。

统计口径（与主分析一致）
------------------------
  * 逐 trial RMSE 的均值 ± 样本标准差(ddof=1)  —— 主分析 26.78 ± 7.38
  * pooled frame-level RMSE（把所有 trial 的帧拼接后统一计算）—— 主分析 24.53

硬门禁
------
σ=0 必须复现主分析：97 trials / 49,002 frames / 26.78 ± 7.38 / pooled 24.53
（相对误差 < 0.5%；trial 数与帧数要求精确相等）。门禁不通过则**不运行 σ>0**，
写出 JSON 并以退出码 2 结束。

用法
----
    .venv\\Scripts\\python.exe experiments\\noise_on_main_pipeline.py

输出
----
    experiments/results/noise_on_main_pipeline.json
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

# joblib 在受限环境中统计物理核心数会带管道 spawn 子进程（本机可能被拒绝），
# 预先固定 CPU 数以避免无关告警。
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# 控制台可见性：Windows 默认按本地代码页输出，中文会乱码
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

# ══════════════════════════════════════════════════════════════
#  1. 复用主分析管线（import，不复制代码）
# ══════════════════════════════════════════════════════════════
_RFA_PATH = PROJECT / "experiments" / "run_final_analysis.py"


def _load_main_pipeline(path: Path):
    """按文件路径安全导入 run_final_analysis。

    该模块有 `if __name__ == "__main__": main()` 保护，导入不会触发分析；
    使用 importlib 按绝对路径加载，避免依赖 CWD / 包结构。
    模块本身不被修改。
    """
    spec = importlib.util.spec_from_file_location("run_final_analysis", str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rfa = _load_main_pipeline(_RFA_PATH)

# 主分析中的权威定义 —— 直接引用，不复制
process_one_trial = rfa.process_one_trial
PATIENT = rfa.PATIENT
MODEL_PATH = Path(rfa.MODEL_PATH)
TRIALS_DIR = Path(rfa.TRIALS_DIR)
EVAL_SPLITS = list(rfa.EVAL_SPLITS)
TORQUE_PEAK_THRESH = float(rfa.TORQUE_PEAK_THRESH)

# 确认复用到的引擎类与主分析是同一个对象
assert rfa.BodySegmentParams is BodySegmentParams
assert rfa.BiomechEngine is BiomechEngine

# ══════════════════════════════════════════════════════════════
#  2. 配置
# ══════════════════════════════════════════════════════════════
SEED = 42
NOISE_SIGMAS = [0, 1, 2, 5]          # 度
POSITION = "站立"                     # 与主分析 L234 相同
KNEE_COL = "knee_angle_r"            # process_one_trial 读取的角度列
OUT_JSON = PROJECT / "experiments" / "results" / "noise_on_main_pipeline.json"
TMP_ROOT = PROJECT / "experiments" / "results" / "noise_on_main_pipeline_tmp"
REF_JSON = PROJECT / "experiments" / "results" / "final_analysis.json"  # 只读交叉核对

# 硬门禁期望值（final_analysis.json 2026-07-31 运行结果；论文报 26.78/7.38/24.53）
EXPECTED = {
    "n_trials": 97,
    "n_frames": 49002,
    "rmse_trial_mean": 26.779,
    "rmse_trial_sd": 7.376,
    "rmse_pooled": 24.533,
}
TOL_REL = 0.005  # 0.5%


# ══════════════════════════════════════════════════════════════
#  3. 工具函数
# ══════════════════════════════════════════════════════════════
def list_trials():
    """与主分析 L237-238 完全相同的 trial 枚举方式。"""
    all_kin = sorted(TRIALS_DIR.rglob("*_kinematics.csv"))
    return [kf for kf in all_kin if kf.parent.parent.name in EVAL_SPLITS]


def read_angle_column(kin_file: Path) -> np.ndarray:
    """读取 knee 角度列（仅供生成噪声；实际处理仍由 process_one_trial 读文件完成）。"""
    df = pd.read_csv(kin_file)
    return df[KNEE_COL].values.astype(float)


def write_noisy_kinematics(src: Path, dst: Path, knee_values: np.ndarray) -> None:
    """把 src 的 kinematics CSV 写到 dst，仅替换 knee_angle_r 列。

    除该列外逐行保留原始文本（不经过 float 格式化往返），保证 time/hip/ankle
    等列与原始文件逐位一致。
    """
    with open(src, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    lines = text.split("\n")
    header = lines[0].rstrip("\r").split(",")
    widx = header.index(KNEE_COL)

    out = [lines[0]]
    k = 0
    n_val = len(knee_values)
    for ln in lines[1:]:
        if ln.strip() == "":
            out.append(ln)
            continue
        parts = ln.split(",")
        if len(parts) != len(header):
            raise ValueError(f"{src.name}: 字段数不一致 ({len(parts)} != {len(header)})")
        if k >= n_val:
            raise ValueError(f"{src.name}: 数据行数多于角度值数")
        v = knee_values[k]
        k += 1
        parts[widx] = "nan" if np.isnan(v) else ("%.17g" % float(v))
        out.append(",".join(parts))
    if k != n_val:
        raise ValueError(f"{src.name}: 数据行数 {k} != 角度值数 {n_val}")

    with open(dst, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(out))


def link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():
        return
    try:
        os.link(str(src), str(dst))
    except OSError:
        shutil.copy2(str(src), str(dst))


def build_mirror(kin_file: Path, sigma: float, knee_values: np.ndarray) -> Path:
    """在临时镜像目录生成 noisy kinematics + dynamics 硬链接，返回新 kinematics 路径。"""
    dyn_src = kin_file.parent / kin_file.name.replace("_kinematics.csv", "_dynamics.csv")
    mirror_dir = TMP_ROOT / f"sigma_{sigma:g}" / kin_file.parent.parent.name / kin_file.parent.name
    mirror_dir.mkdir(parents=True, exist_ok=True)
    dst_kin = mirror_dir / kin_file.name
    write_noisy_kinematics(kin_file, dst_kin, knee_values)
    link_or_copy(dyn_src, mirror_dir / dyn_src.name)
    return dst_kin


def summarize(rmse_by_trial: dict, frames_by_trial: dict) -> dict:
    """与主分析一致的汇总：逐 trial RMSE 均值 ± SD(ddof=1)。"""
    labels = list(rmse_by_trial.keys())
    arr = np.array([rmse_by_trial[k] for k in labels], dtype=float)
    return {
        "labels": labels,
        "n_trials": int(len(labels)),
        "n_frames": int(sum(frames_by_trial[k] for k in labels)),
        "rmse_trial_mean": float(arr.mean()),
        "rmse_trial_sd": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "rmse_trial_median": float(np.median(arr)),
        "rmse_trial_min": float(arr.min()),
        "rmse_trial_max": float(arr.max()),
    }


def rel_err(measured: float, expected: float) -> float:
    return abs(measured - expected) / abs(expected) if expected != 0 else float("inf")


# ══════════════════════════════════════════════════════════════
#  4. 单次 pass：在一个 σ 下跑完所有 trial
# ══════════════════════════════════════════════════════════════
def run_sigma(sigma: float, kin_files, engine, use_writeback: bool = False) -> dict:
    """在给定 σ 下处理所有 trial（全部经由 process_one_trial）。

    use_writeback=True 时，σ=0 也走"写文件再读回"的注入路径，仅用于验证注入
    通路本身无副作用；正式 σ=0 结果始终用原始文件。
    """
    rmse_by_trial = {}
    frames_by_trial = {}
    err_sq_sum = 0.0
    failures = []
    skipped = []
    n_est_nonfinite = 0

    for idx, kf in enumerate(kin_files):
        label = f"{kf.parent.parent.name}/{kf.parent.name}"
        target = kf
        if sigma > 0 or use_writeback:
            angle = read_angle_column(kf)
            if sigma > 0:
                rng = np.random.default_rng([SEED, idx])
                unit = rng.standard_normal(len(angle))
                noisy = angle + float(sigma) * unit
            else:
                noisy = angle.copy()
            target = build_mirror(kf, sigma, noisy)

        try:
            res = process_one_trial(target, engine, return_arrays=True)
        except Exception as e:  # 兜底 IO/解析异常；引擎异常已在 process_one_trial 内部捕获
            failures.append(f"{label} (sigma={sigma:g}): {type(e).__name__}: {e}")
            continue

        if res is None:
            # 与主分析一致：None 表示未通过峰值/长度/文件过滤，跳过该 trial
            skipped.append(label)
            continue

        est = res.pop("_est")
        gt = res.pop("_gt")
        lbl = res["trial"]
        rmse_by_trial[lbl] = float(res["rmse_Nm"])
        frames_by_trial[lbl] = int(res["n_frames"])
        err_sq_sum += float(np.sum((est - gt) ** 2))
        n_est_nonfinite += int(np.sum(~np.isfinite(est)))

    return {
        "rmse_by_trial": rmse_by_trial,
        "frames_by_trial": frames_by_trial,
        "err_sq_sum": float(err_sq_sum),
        "failures": failures,
        "skipped": skipped,
        "n_est_nonfinite": n_est_nonfinite,
    }


def pass_record(p: dict) -> dict:
    s = summarize(p["rmse_by_trial"], p["frames_by_trial"])
    s["rmse_by_trial"] = p["rmse_by_trial"]
    s["frames_by_trial"] = p["frames_by_trial"]
    s["rmse_pooled"] = (float(np.sqrt(p["err_sq_sum"] / s["n_frames"]))
                        if s["n_frames"] else float("nan"))
    s["failures"] = p["failures"]
    s["skipped"] = p["skipped"]
    s["skipped_n"] = len(p["skipped"])
    s["n_est_nonfinite"] = p["n_est_nonfinite"]
    return s


# ══════════════════════════════════════════════════════════════
#  5. 主流程
# ══════════════════════════════════════════════════════════════
def main() -> int:
    t_start = time.time()
    np.random.seed(SEED)  # 记录并固定全局种子（实际噪声使用逐 trial 的 default_rng）

    print("=" * 78)
    print("噪声敏感性分析 —— 完全复用主分析管线 (run_final_analysis.process_one_trial)")
    print("=" * 78)
    print(f"[来源] {_RFA_PATH}")
    print(f"[模型] {MODEL_PATH}")
    print(f"[数据] {TRIALS_DIR}")
    print(f"[切分] {EVAL_SPLITS}")
    print(f"[受试者] {PATIENT}")
    print(f"[噪声] 列={KNEE_COL}, σ={NOISE_SIGMAS} 度, seed={SEED}, "
          f"逐 trial RNG=default_rng([{SEED}, trial_idx])")

    kin_files = list_trials()
    n_total = len(kin_files)
    print(f"[数据] split0+1 kinematics 文件: {n_total}")

    # 引擎构造：与主分析 L233-234 完全一致
    seg = BodySegmentParams(PATIENT)
    engine = BiomechEngine(seg, position=POSITION, correction_model=str(MODEL_PATH))

    # ── Pass A: σ=0（原始文件，主分析代码路径）──
    print("\n[Pass A] σ=0 跑主分析代码路径 ...")
    t0 = time.time()
    p0 = run_sigma(0.0, kin_files, engine, use_writeback=False)
    s0 = pass_record(p0)
    print(f"  n_trials={s0['n_trials']}, n_frames={s0['n_frames']}, "
          f"trial RMSE={s0['rmse_trial_mean']:.4f} ± {s0['rmse_trial_sd']:.4f}, "
          f"pooled={s0['rmse_pooled']:.4f}  ({time.time()-t0:.1f}s)")

    # ── Pass A2: σ=0 走"写文件再读回"路径（验证注入通路无副作用）──
    print("[Pass A2] σ=0 走文件注入通路（fidelity check）...")
    t0 = time.time()
    p0wb = run_sigma(0.0, kin_files, engine, use_writeback=True)
    s0wb = pass_record(p0wb)
    wb_deltas = [abs(s0wb["rmse_by_trial"][k] - s0["rmse_by_trial"][k])
                 for k in s0["rmse_by_trial"] if k in s0wb["rmse_by_trial"]]
    writeback_delta = float(max(wb_deltas)) if wb_deltas else float("nan")
    print(f"  最大单 trial |ΔRMSE| = {writeback_delta:.3e} N·m  ({time.time()-t0:.1f}s)")

    # ── 交叉核对 final_analysis.json 的逐 trial RMSE ──
    ref_check = {"available": False}
    if REF_JSON.exists():
        try:
            ref = json.loads(REF_JSON.read_text(encoding="utf-8"))
            ref_map = {t["trial"]: float(t["rmse_Nm"]) for t in ref.get("per_trial", [])}
            common = [k for k in s0["rmse_by_trial"] if k in ref_map]
            diffs = [abs(s0["rmse_by_trial"][k] - ref_map[k]) for k in common]
            ref_check = {
                "available": True,
                "file": str(REF_JSON),
                "n_common_trials": len(common),
                "max_abs_diff_rmse": float(max(diffs)) if diffs else float("nan"),
                "mean_abs_diff_rmse": float(np.mean(diffs)) if diffs else float("nan"),
                "labels_only_in_ref": sorted(set(ref_map) - set(s0["rmse_by_trial"])),
                "labels_only_in_run": sorted(set(s0["rmse_by_trial"]) - set(ref_map)),
            }
            print(f"[核对] final_analysis.json: 共同 trial={ref_check['n_common_trials']}, "
                  f"最大 |ΔRMSE|={ref_check['max_abs_diff_rmse']:.3e}")
        except Exception as e:
            ref_check = {"available": False, "error": str(e)}

    # ── 硬门禁 ──
    checks = []

    def add_check(name, expected, measured, tol_rel, exact=False, absolute=False):
        if exact:
            passed = int(expected) == int(measured)
            rel = 0.0 if passed else float("inf")
        elif absolute:
            rel = float("nan")
            passed = bool(np.isfinite(measured) and measured <= tol_rel)
        else:
            rel = rel_err(measured, expected)
            passed = rel < tol_rel
        checks.append({
            "name": name,
            "expected": expected,
            "measured": measured,
            "rel_err": None if (np.isinf(rel) or np.isnan(rel)) else float(rel),
            "tol_rel": 0.0 if exact else float(tol_rel),
            "exact": bool(exact),
            "absolute": bool(absolute),
            "passed": bool(passed),
        })

    add_check("n_trials", EXPECTED["n_trials"], s0["n_trials"], 0, exact=True)
    add_check("n_frames", EXPECTED["n_frames"], s0["n_frames"], 0, exact=True)
    add_check("rmse_trial_mean_Nm", EXPECTED["rmse_trial_mean"],
              s0["rmse_trial_mean"], TOL_REL)
    add_check("rmse_trial_sd_Nm", EXPECTED["rmse_trial_sd"],
              s0["rmse_trial_sd"], TOL_REL)
    add_check("rmse_pooled_Nm", EXPECTED["rmse_pooled"],
              s0["rmse_pooled"], TOL_REL)
    if ref_check.get("available") and ref_check.get("n_common_trials", 0) > 0:
        add_check("per_trial_max_abs_diff_vs_final_analysis", 0.0,
                  ref_check["max_abs_diff_rmse"], 1e-6, absolute=True)
    add_check("writeback_path_max_abs_delta_rmse", 0.0, writeback_delta,
              1e-6, absolute=True)
    gate_passed = all(c["passed"] for c in checks)

    print("\n" + "-" * 78)
    print("σ=0 硬门禁")
    print("-" * 78)
    print(f"{'指标':<42}{'期望':>12}{'实测':>14}{'误差':>10}  结果")
    for c in checks:
        if c["absolute"]:
            err_txt = f"{c['measured']:.2e}"
        elif c["exact"]:
            err_txt = "精确"
        else:
            err_txt = f"{c['rel_err']*100:.3f}%"
        print(f"{c['name']:<42}{str(c['expected']):>12}{c['measured']:>14.4f}"
              f"{err_txt:>10}  {'PASS' if c['passed'] else 'FAIL'}")
    print("-" * 78)
    print(f"门禁结果: {'通过 ✅' if gate_passed else '未通过 ❌'}")

    output = {
        "description": "噪声敏感性分析：膝关节角度 (knee_angle_r) 叠加高斯噪声，"
                       "全部单 trial 处理与指标计算复用 experiments/run_final_analysis.py "
                       "的 process_one_trial（与主分析同一代码路径）。",
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "script": str(Path(__file__).resolve()),
        "pipeline_source": str(_RFA_PATH),
        "parameters": {
            "patient": PATIENT,
            "position": POSITION,
            "model_path": str(MODEL_PATH),
            "trials_dir": str(TRIALS_DIR),
            "eval_splits": EVAL_SPLITS,
            "torque_peak_threshold_Nm": TORQUE_PEAK_THRESH,
            "n_kinematics_files_in_splits": n_total,
            "noise": {
                "column": KNEE_COL,
                "unit": "degree",
                "sigmas_deg": NOISE_SIGMAS,
                "seed": SEED,
                "generator": "numpy.random.default_rng([SEED, trial_idx]).standard_normal(n_rows)",
                "design": "每个 trial 只生成一组单位正态噪声 u_i；σ 下 angle_noisy = angle + σ*u_i。"
                          "同一 trial 各 σ 使用同一实现（线性缩放，σ=1 的噪声包含于 σ=5），"
                          "σ=0 为不加噪声。trial_idx 为排序后全部 split0+1 kinematics 文件中的 0 基下标。",
            },
            "statistics": {
                "rmse_trial_mean": "逐 trial RMSE 的算术平均（与 run_final_analysis L332 一致）",
                "rmse_trial_sd": "逐 trial RMSE 的样本标准差 ddof=1（同上）",
                "rmse_pooled": "拼接全部 trial 的帧后统一计算的 RMSE（同上 L311）",
            },
            "seeds": {"global_np_random_seed": SEED,
                      "per_trial_default_rng": [SEED, "trial_idx"]},
        },
        "gate": {
            "passed": bool(gate_passed),
            "tolerance_rel": TOL_REL,
            "expected": EXPECTED,
            "checks": checks,
            "final_analysis_json_crosscheck": ref_check,
        },
        "sigma0": {
            "n_trials": s0["n_trials"],
            "n_frames": s0["n_frames"],
            "rmse_trial_mean": round(s0["rmse_trial_mean"], 6),
            "rmse_trial_sd": round(s0["rmse_trial_sd"], 6),
            "rmse_pooled": round(s0["rmse_pooled"], 6),
            "skipped_n": s0["skipped_n"],
            "failure_n": len(s0["failures"]),
        },
        "writeback_fidelity": {
            "max_abs_delta_rmse_Nm": (float(writeback_delta)
                                      if np.isfinite(writeback_delta) else None),
            "rmse_trial_mean": round(s0wb["rmse_trial_mean"], 6),
            "rmse_pooled": round(s0wb["rmse_pooled"], 6),
            "description": "σ=0 走'改写CSV→读回'注入路径与原始文件路径的逐 trial RMSE 最大绝对差。",
        },
    }

    if not gate_passed:
        output["results"] = {}
        output["per_trial_rmse"] = {}
        output["note"] = ("GATE FAILED — 按任务要求未运行 σ>0。"
                          "请检查 gate.checks 中未通过项的差异原因。")
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        print(f"\n[中止] σ=0 未复现主分析，已停止，不运行 σ>0。JSON → {OUT_JSON}")
        return 2

    # ── Pass B: σ>0 ──
    passes = {"0": p0}
    results = {}
    sigma0_mean = s0["rmse_trial_mean"]
    results["0"] = {
        "sigma_deg": 0,
        "n_trials": s0["n_trials"],
        "n_frames": s0["n_frames"],
        "rmse_trial_mean": round(s0["rmse_trial_mean"], 6),
        "rmse_trial_sd": round(s0["rmse_trial_sd"], 6),
        "rmse_trial_median": round(s0["rmse_trial_median"], 6),
        "rmse_trial_min": round(s0["rmse_trial_min"], 6),
        "rmse_trial_max": round(s0["rmse_trial_max"], 6),
        "rmse_pooled": round(s0["rmse_pooled"], 6),
        "rmse_increase_vs_sigma0_pct": 0.0,
        "pooled_increase_vs_sigma0_pct": 0.0,
        "skipped_n": s0["skipped_n"],
        "failure_n": len(s0["failures"]),
    }

    for sigma in NOISE_SIGMAS:
        if sigma == 0:
            continue
        print(f"\n[Pass B] σ={sigma} 度 ...")
        t0 = time.time()
        p = run_sigma(float(sigma), kin_files, engine)
        s = pass_record(p)
        labels = set(s["labels"])
        if labels != set(s0["labels"]):
            missing = sorted(set(s0["labels"]) - labels)
            extra = sorted(labels - set(s0["labels"]))
            print(f"  ⚠ trial 集合与 σ=0 不一致: 缺失={missing}, 新增={extra}")
        passes[str(sigma)] = p
        results[str(sigma)] = {
            "sigma_deg": sigma,
            "n_trials": s["n_trials"],
            "n_frames": s["n_frames"],
            "rmse_trial_mean": round(s["rmse_trial_mean"], 6),
            "rmse_trial_sd": round(s["rmse_trial_sd"], 6),
            "rmse_trial_median": round(s["rmse_trial_median"], 6),
            "rmse_trial_min": round(s["rmse_trial_min"], 6),
            "rmse_trial_max": round(s["rmse_trial_max"], 6),
            "rmse_pooled": round(s["rmse_pooled"], 6),
            "rmse_increase_vs_sigma0_pct": round(
                (s["rmse_trial_mean"] - sigma0_mean) / sigma0_mean * 100.0, 4),
            "pooled_increase_vs_sigma0_pct": round(
                (s["rmse_pooled"] - s0["rmse_pooled"]) / s0["rmse_pooled"] * 100.0, 4),
            "skipped_n": s["skipped_n"],
            "failure_n": len(s["failures"]),
            "failures": s["failures"],
            "trial_set_matches_sigma0": bool(labels == set(s0["labels"])),
        }
        print(f"  n_trials={s['n_trials']}, n_frames={s['n_frames']}, "
              f"trial RMSE={s['rmse_trial_mean']:.4f} ± {s['rmse_trial_sd']:.4f}, "
              f"pooled={s['rmse_pooled']:.4f}, "
              f"Δ={results[str(sigma)]['rmse_increase_vs_sigma0_pct']:+.2f}%  "
              f"({time.time()-t0:.1f}s)")

    # ── 确定性抽查：新引擎重跑 3 个 trial（σ=2）──
    determ = []
    fresh = BiomechEngine(seg, position=POSITION, correction_model=str(MODEL_PATH))
    for idx, kf in enumerate(kin_files[:3]):
        angle = read_angle_column(kf)
        rng = np.random.default_rng([SEED, idx])
        noisy = angle + 2.0 * rng.standard_normal(len(angle))
        target = build_mirror(kf, 2, noisy)
        res = process_one_trial(target, fresh, return_arrays=True)
        if res is None:
            continue
        lbl = res["trial"]
        first = passes["2"]["rmse_by_trial"].get(lbl)
        determ.append({
            "trial": lbl,
            "rmse_first_pass": round(first, 9) if first is not None else None,
            "rmse_repeat_fresh_engine": round(float(res["rmse_Nm"]), 9),
            "abs_diff": round(abs(first - float(res["rmse_Nm"])), 12) if first is not None else None,
        })
    max_det = max((d["abs_diff"] for d in determ if d["abs_diff"] is not None), default=float("nan"))
    output["determinism_check"] = {
        "description": "用全新 BiomechEngine 重跑前 3 个 trial 的 σ=2，与首轮结果比较。",
        "max_abs_diff_rmse": (float(max_det) if np.isfinite(max_det) else None),
        "items": determ,
    }
    output["results"] = results

    # ── 逐 trial 明细 ──
    per_trial = {}
    for lbl in s0["labels"]:
        per_trial[lbl] = {
            "n_frames": int(s0["frames_by_trial"][lbl]),
            "rmse_Nm": {str(sig): round(passes[str(sig)]["rmse_by_trial"][lbl], 6)
                        for sig in NOISE_SIGMAS
                        if lbl in passes[str(sig)]["rmse_by_trial"]},
        }
    output["per_trial_rmse"] = per_trial
    output["skipped_trials"] = s0["skipped"]

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    # ── 打印汇总表 ──
    print("\n" + "=" * 78)
    print("汇总（trial RMSE = 逐 trial RMSE 均值 ± SD(ddof=1)；pooled = 全部帧拼接）")
    print("=" * 78)
    print(f"{'σ(deg)':>7} {'n_trials':>9} {'n_frames':>9} {'trial RMSE':>20} "
          f"{'pooled':>10} {'Δtrial':>9} {'Δpooled':>9}")
    print("-" * 78)
    for sigma in NOISE_SIGMAS:
        r = results[str(sigma)]
        print(f"{sigma:>7d} {r['n_trials']:>9d} {r['n_frames']:>9d} "
              f"{r['rmse_trial_mean']:>12.3f} ± {r['rmse_trial_sd']:<6.3f} "
              f"{r['rmse_pooled']:>10.3f} {r['rmse_increase_vs_sigma0_pct']:>+8.2f}% "
              f"{r['pooled_increase_vs_sigma0_pct']:>+8.2f}%")
    print("=" * 78)
    print(f"\n[确定性] σ=2 重跑最大 |ΔRMSE| = {max_det:.3e} N·m" if np.isfinite(max_det)
          else "\n[确定性] N/A")
    print(f"[保存] → {OUT_JSON}")
    print(f"[耗时] {time.time()-t_start:.1f}s")

    # 清理临时 CSV（可由脚本完全重生成）
    try:
        shutil.rmtree(TMP_ROOT)
        print(f"[清理] 已删除临时目录 {TMP_ROOT}")
    except Exception as e:
        print(f"[清理] 跳过: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
