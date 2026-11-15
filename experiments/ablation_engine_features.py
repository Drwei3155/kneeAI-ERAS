#!/usr/bin/env python3
"""
ablation_engine_features.py — 用「引擎自身特征」重做纯 ML 对照 + 置换重要性
============================================================================
为什么需要这个脚本 (前两版消融的教训)
----------------------------------------------------------------------------
v1 (ablation_pureml_and_importance.py) 复用
    train_correction_model.load_and_process_trial 的特征构造,
    → 留出域 RMSE = 21.88 N·m。

v2 (ablation_published_protocol.py) 只修了帧掩码 (GT!=0), 仍用 v1 的特征,
    → 22.1% 的增量结论不变, 但绝对 RMSE 与论文 26.78 仍不符。

v3 (本脚本) 定位到真正的分歧点: **引擎推理时用的特征与训练脚本不同**。
    逐列对比 biomech_engine.py:1396-1421 与
    train_correction_model.py:127-153, 差异如下:

      特征            引擎推理 (biomech_engine)      训练脚本 (train_correction)
      angle           ang_s  = 滤波+Kalman 平滑后      raw knee_angle_r
      omega           omega_deg (平滑后求导)           np.gradient(raw angle)
      alpha           alpha_deg (平滑后二阶导)         np.gradient(omega)
      sin/cos/sin2a   基于平滑 angle                  基于 raw angle
      a*w/100, vel_pos 基于平滑 angle/omega            基于 raw angle/omega
      hip, ankle      一致                            一致
      M_net, GRF      一致 (同一物理模型)             一致

    实测 trial_0: alpha 最大差 3830 (量级差异!), omega 最大差 24,
    angle 最大差 0.18。而 M_net / GRF 逐位相同。

    这是真实的 **训练/推理特征不一致 (train-serving skew)**:
    模型在未平滑运动学特征上训练, 却在平滑特征上推理。

对消融的影响
----------------------------------------------------------------------------
若要复现论文的 26.78 N·m 并给出可信的对照, 必须用**引擎自身的特征**
训练对照模型, 否则对照与部署条件不一致。

本脚本因而:
  1. 用与引擎逐行等价的特征构造器重建训练域/留出域特征 (并逐位校验);
  2. 在同一划分上训练 对照A (完整15特征) 与 对照B (置零物理特征);
  3. 在引擎实际使用的帧集合上评估, 并核对能复现 26.78 ± 7.38;
  4. 报告置换特征重要性。

输出: experiments/results/ablation_engine_features.json
"""
from __future__ import annotations

import json
import pickle
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams  # noqa: E402

MODEL_PATH = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
DATA_ROOT = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
OUT_JSON = PROJECT / "experiments" / "results" / "ablation_engine_features.json"
CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"

TRAIN_SPLITS = ["AB06_split2", "AB06_split3", "AB06_split4"]
EVAL_SPLITS = ["AB06_split0", "AB06_split1"]

PATIENT = {
    "weight": 74.8, "height": 180.0, "age": 28,
    "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他",
}
MAX_PEAK_TORQUE = 150.0
MIN_ROM, MAX_ROM = 20, 85
PHYSICS_IDX = [10, 11]
RNG_SEED = 42
N_PERM = 10

FEATURE_NAMES = [
    "angle", "sin(angle)", "cos(angle)", "omega", "|omega|",
    "omega*sign(angle)", "alpha", "hip_angle", "ankle_angle",
    "angle*omega/100", "M_net", "GRF/100", "omega_direction",
    "sin(2*angle)", "vel_pos",
]


def log(m=""):
    print(m, flush=True)


class _Spy:
    """包裹真实模型以截获引擎内部构造的 15 维特征矩阵。"""

    def __init__(self, real):
        self.real = real
        self.captured = None

    def predict(self, F):
        self.captured = np.array(F, dtype=float)
        return self.real.predict(F)


def trial_dirs(splits):
    out = []
    for sp in splits:
        d = DATA_ROOT / sp
        if d.is_dir():
            out += sorted(x for x in d.glob("trial_*") if x.is_dir())
    return out


def engine_features(td: Path, split: str, spy: _Spy):
    """跑一次引擎 (correction_model=Spy), 截获其内部特征矩阵与最终力矩。

    返回 dict 或 None。特征顺序与 biomech_engine.py:1405-1421 完全一致。
    """
    kin = sorted(td.glob("*kinematics*.csv"))
    dyn = sorted(td.glob("*dynamics*.csv"))
    if not kin or not dyn:
        return None
    dk = pd.read_csv(kin[0])
    dd = pd.read_csv(dyn[0])
    if "knee_angle_r" not in dk.columns or "knee_angle_r" not in dd.columns:
        return None

    angle = dk["knee_angle_r"].values.astype(float)
    gt = -dd["knee_angle_r"].values.astype(float)
    dt = float(np.mean(np.diff(dk["time"]))) if len(dk) > 1 else 0.005
    fps = 1.0 / max(dt, 0.0001)

    peak = float(np.max(np.abs(gt)))
    if peak > MAX_PEAK_TORQUE:
        return None
    rom = float(np.max(angle) - np.min(angle))
    if rom < MIN_ROM or rom > MAX_ROM:
        return None

    hip = dk.get("hip_flexion_r", pd.Series(np.zeros(len(dk)))).values.astype(float)
    ankle = dk.get("ankle_angle_r", pd.Series(np.zeros(len(dk)))).values.astype(float)

    seg = BodySegmentParams(PATIENT)
    eng = BiomechEngine(seg, position="站立")
    spy.captured = None
    eng._correction_model = spy
    bio = eng.process(
        angles_deg=angle.tolist(), fps=fps, frame_phases=None, gait_speed_ms=1.2,
        hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist(),
    )
    if spy.captured is None or len(spy.captured) == 0:
        return None
    F = spy.captured                              # 已由引擎做过 ~isnan 行过滤

    m_net = np.array(bio["torque_net"])
    min_len = min(len(m_net), len(gt), len(angle))
    gt_c, angle_c = gt[:min_len], angle[:min_len]

    # 引擎内部对齐规则 (biomech_engine.py:1401-1428):
    #   _min_c = min(len(ang_s), len(hip), len(ankle), len(M_net), len(grf_vertical))
    #   特征行 = _min_c 内所有有限行
    grf = np.array(bio.get("grf_vertical", []))
    _min_c = min(len(bio["angle_smooth"]), len(hip), len(ankle), len(m_net),
                 len(grf) if len(grf) else len(m_net), min_len)
    keep = np.zeros(min_len, dtype=bool)
    keep[:_min_c] = ~np.isnan(m_net[:_min_c])
    if len(F) != int(keep.sum()):
        raise RuntimeError(
            f"特征行数 {len(F)} != 掩码内帧数 {int(keep.sum())} "
            f"({td.parent.name}/{td.name}); 对齐规则需重新推导")

    # 关键: bio["torque_net"] 已含 GBM 校正。训练目标 residual = GT - 未校正M_net,
    # 故必须再跑一次「无校正模型」的引擎取未校正 M_net。
    eng_raw = BiomechEngine(seg, position="站立")           # correction_model=None
    bio_raw = eng_raw.process(
        angles_deg=angle.tolist(), fps=fps, frame_phases=None, gait_speed_ms=1.2,
        hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist(),
    )
    m_net_raw = np.array(bio_raw["torque_net"])[:min_len]

    return {
        "F": F, "keep": keep,
        "m_net_raw": m_net_raw,          # 未校正物理输出 (训练目标用)
        "m_net_corr": m_net[:min_len],   # 引擎已校正输出 (用于核对论文数字)
        "gt": gt_c, "peak": peak, "rom": rom,
    }


def fit_hgb(X, y):
    m = HistGradientBoostingRegressor(
        max_iter=200, max_depth=6, learning_rate=0.05,
        min_samples_leaf=5, l2_regularization=0.1,
        early_stopping=True, validation_fraction=0.1,
        n_iter_no_change=15, random_state=RNG_SEED, verbose=0,
    )
    m.fit(X, y)
    return m


def main():
    t0 = time.time()
    log("=" * 76)
    log("消融 v3: 引擎自身特征 + 纯 ML 对照 + 置换特征重要性")
    log("=" * 76)

    pub = pickle.load(open(MODEL_PATH, "rb"))["model"]
    spy = _Spy(pub)

    if CACHE.exists():
        log("\n[1/5] 载入缓存 ...")
        z = np.load(CACHE, allow_pickle=True)
        Ftr, ytr = z["Ftr"], z["ytr"]
        Fev, yev, keep_ev = z["Fev"], z["yev"], z["keep_ev"]
        Mraw_ev, Mcorr_ev, GT_ev = z["Mraw_ev"], z["Mcorr_ev"], z["GT_ev"]
        n_tr = int(z["n_tr"]); n_ev = int(z["n_ev"])
        log(f"  train {Ftr.shape}  eval {Fev.shape}")
    else:
        log("\n[1/5] 用引擎特征构造器重建数据 ...")
        rows_tr, rows_ev = [], []
        for tag, splits, sink in (("训练域", TRAIN_SPLITS, rows_tr),
                                  ("留出域", EVAL_SPLITS, rows_ev)):
            dirs = trial_dirs(splits)
            got = 0
            for td in dirs:
                r = engine_features(td, td.parent.name, spy)
                if r is not None:
                    sink.append(r); got += 1
            log(f"  {tag}: {len(dirs)} 目录 -> {got} trials")
        n_tr, n_ev = len(rows_tr), len(rows_ev)

        def stack(rows):
            F = np.vstack([r["F"] for r in rows])
            keep = np.concatenate([r["keep"] for r in rows])
            mraw = np.concatenate([r["m_net_raw"] for r in rows])
            mcor = np.concatenate([r["m_net_corr"] for r in rows])
            gt = np.concatenate([r["gt"] for r in rows])
            seg = [len(r["F"]) for r in rows]
            return F, keep, mraw, mcor, gt, seg

        Ftr, keep_tr, Mraw_tr, Mcor_tr, GT_tr, _ = stack(rows_tr)
        Fev, keep_ev, Mraw_ev, Mcor_ev, GT_ev, seg_ev = stack(rows_ev)
        ytr = GT_tr - Mraw_tr
        yev = GT_ev - Mraw_ev
        np.savez_compressed(CACHE, Ftr=Ftr, ytr=ytr, Fev=Fev, yev=yev,
                            keep_ev=keep_ev, Mraw_ev=Mraw_ev, Mcorr_ev=Mcor_ev,
                            GT_ev=GT_ev, seg_ev=np.array(seg_ev),
                            n_tr=n_tr, n_ev=n_ev)
        log(f"  缓存已写出: {CACHE.name}")

    _z = np.load(CACHE, allow_pickle=True)
    seg_ev = _z["seg_ev"]
    Mraw_ev, Mcorr_ev, GT_ev = _z["Mraw_ev"], _z["Mcorr_ev"], _z["GT_ev"]
    Fev, yev, keep_ev = _z["Fev"], _z["yev"], _z["keep_ev"]
    Ftr, ytr = _z["Ftr"], _z["ytr"]

    log(f"\n[2/5] 数据规模: 训练 {Ftr.shape[0]:,} 帧 / {n_tr} trials; "
        f"留出 {Fev.shape[0]:,} 帧 / {n_ev} trials")
    log(f"  留出域引擎帧掩码 (GT!=0): {int(keep_ev.sum()):,} 帧")

    idx = np.arange(Ftr.shape[0])
    tr_idx, _ = train_test_split(idx, test_size=0.10, random_state=RNG_SEED)
    # 置换重要性必须在**拟合时未见过的**样本上计算; 否则度量的是记忆而非依赖。
    # 再从训练子集切出 10% 作为 importance 评估集 (与模型自身 early-stopping
    # 的 validation_fraction 无关, 保证干净)。
    fit_idx, imp_idx = train_test_split(tr_idx, test_size=0.1111,
                                        random_state=RNG_SEED)

    # ── 核对: 引擎自身校正输出 (不经本脚本重建) 应复现论文数字 ──
    err_engine = Mcorr_ev - GT_ev
    per_trial = []
    off = 0
    for n in seg_ev:
        sl = slice(off, off + n)
        m = keep_ev[sl] & (GT_ev[sl] != 0)
        if int(m.sum()) >= 20:
            per_trial.append(float(np.sqrt(np.mean(err_engine[sl][m] ** 2))))
        off += n
    per_trial = np.array(per_trial)
    m_pub = keep_ev & (GT_ev != 0)
    log(f"\n[3/5] 复现核对: 引擎自身校正输出 (correction_model=gbm_correction_heldout.pkl)")
    log(f"  pooled RMSE      = {np.sqrt(np.mean(err_engine[m_pub]**2)):.3f} N·m"
        f"   (论文 24.533)")
    log(f"  trial 级 RMSE    = {per_trial.mean():.2f} ± {per_trial.std(ddof=1):.2f} N·m"
        f"  (n={per_trial.size}; 论文 26.78 ± 7.38, n=97)")
    log(f"  pooled r(est,GT) = {stats.pearsonr(Mcorr_ev[m_pub], GT_ev[m_pub])[0]:.4f}"
        f"   (论文 0.1358)")
    RMSE_ENGINE_POOLED = float(np.sqrt(np.mean(err_engine[m_pub]**2)))

    # ── 对照训练 ──
    log(f"\n[4/5] 训练对照 (同一划分) ...")
    log(f"  拟合子集 {len(fit_idx):,} 帧 / 置换重要性评估子集 {len(imp_idx):,} 帧")
    Xa = Ftr[fit_idx]; ya = ytr[fit_idx]
    model_A = fit_hgb(Xa, ya)
    Xa_pure = Xa.copy(); Xa_pure[:, PHYSICS_IDX] = 0.0
    model_B = fit_hgb(Xa_pure, ya)
    Fev_pure = Fev.copy(); Fev_pure[:, PHYSICS_IDX] = 0.0

    def icc21(x, y):
        """ICC(2,1) absolute agreement, single measures (与 run_final_analysis 同式)。"""
        d = np.column_stack([x, y]); n, k = d.shape
        if n < 3:
            return float("nan")
        grand = d.mean(); rm = d.mean(axis=1); cm = d.mean(axis=0)
        ss_tot = ((d - grand) ** 2).sum()
        ss_row = ((rm - grand) ** 2).sum() * k
        ss_col = ((cm - grand) ** 2).sum() * n
        ss_err = ss_tot - ss_row - ss_col
        ms_r = ss_row / (n - 1); ms_c = ss_col / (k - 1)
        ms_e = ss_err / ((n - 1) * (k - 1))
        den = ms_r + (k - 1) * ms_e + k * (ms_c - ms_e) / n
        return float((ms_r - ms_e) / den) if den != 0 else float("nan")

    def waveform_metrics(est):
        """波形保真度指标 —— RMSE 无法反映的部分。

        pooled RMSE 主要由**系统性偏置**决定, 一个"压平"的常数预测器即可
        把 RMSE 压到最低。故必须同时报告:
          WAI   : 逐 trial ICC(2,1) 波形一致性 (均值)。仿射缩放下不变,
                  只有加性偏移会改变它, 故它度量"形状落在何处"。
          slope : 逐 trial OLS 斜率的中位数 (1.0 = 振幅无压缩)。
                  —— 这是振幅压缩的直接指标。
        注: 峰值估计不在此处报告, 因论文表 2 已按 final_analysis 口径给出
            (trial-peak 55.9 vs 75.9 N·m); 此处避免口径混淆。
        """
        wai, slopes = [], []
        off = 0
        for n in seg_ev:
            g = GT_ev[off:off + n]
            x = est[off:off + n]
            k = ~np.isnan(g) & ~np.isnan(x) & (g != 0)
            if int(k.sum()) >= 20:
                xk, gk = x[k], g[k]
                wai.append(icc21(xk, gk))
                if np.std(xk) > 0:
                    slopes.append(float(np.polyfit(gk, xk, 1)[0]))
            off += n
        wai = np.array([w for w in wai if np.isfinite(w)])
        return {
            "wai_mean": float(wai.mean()) if wai.size else float("nan"),
            "wai_sd": float(wai.std(ddof=1)) if wai.size > 1 else float("nan"),
            "ols_slope_median": float(np.median(slopes)) if slopes else float("nan"),
        }

    def ev(corr):
        err = corr - yev
        m = m_pub                      # 与论文口径一致: 剔 GT==0
        est = Mraw_ev + corr
        out = {
            "rmse": float(np.sqrt(np.mean(err[m]**2))),
            "mae": float(np.mean(np.abs(err[m]))),
            "bias": float(np.mean(err[m])),
            "r_est_gt": float(stats.pearsonr(est[m], GT_ev[m])[0]),
            "r_corr_resid": float(stats.pearsonr(corr[m], yev[m])[0]),
            "n_frames": int(m.sum()),
        }
        out.update(waveform_metrics(est))
        return out

    A = ev(model_A.predict(Fev))
    B = ev(model_B.predict(Fev_pure))
    P = ev(pub.predict(Fev))
    Z = ev(np.zeros_like(yev))
    # 关键对照: 常数预测器 —— 检验 RMSE 是否可被"压平"刷低
    # est 恒等于参考均值 => corr = est - M_net
    const_est = float(GT_ev[m_pub].mean())
    CONST = ev(np.full_like(yev, const_est) - Mraw_ev)
    CONST["note"] = ("est = mean(reference) (constant, contains no waveform information). "
                     "If a constant beats a model on RMSE, RMSE is dominated by systematic "
                     "bias and cannot index waveform accuracy.")
    CONST["const_value"] = const_est

    log(f"\n  {'模型':<30}{'RMSE':>9}{'MAE':>9}{'r(est,GT)':>11}{'r(corr,res)':>13}")
    for tag, d in (("物理基线 (未校正)", Z),
                   ("已发布模型 (重建校正)", P),
                   ("对照A 完整15特征", A),
                   ("对照B 纯ML(置零物理)", B)):
        log(f"  {tag:<30}{d['rmse']:>9.3f}{d['mae']:>9.3f}"
            f"{d['r_est_gt']:>11.4f}{d['r_corr_resid']:>13.4f}")

    log(f"\n  === 波形保真度 (RMSE 无法反映的部分) ===")
    log(f"  {'模型':<30}{'pooled RMSE':>12}{'WAI':>9}{'OLS斜率':>10}")
    for tag, d in (("物理基线 (未校正)", Z),
                   ("已发布模型 (重建校正)", P),
                   ("对照A 完整15特征", A),
                   ("对照B 纯ML(置零物理)", B),
                   ("常数预测器 (无波形信息)", CONST)):
        log(f"  {tag:<30}{d['rmse']:>12.3f}{d['wai_mean']:>9.4f}"
            f"{d['ols_slope_median']:>10.3f}")
    log(f"\n  !! 常数预测器 pooled RMSE = {CONST['rmse']:.3f} N·m "
        f"({'低于' if CONST['rmse'] < A['rmse'] else '高于'} 全特征模型 A 的 {A['rmse']:.3f})")
    log(f"     但 WAI = {CONST['wai_mean']:.4f}, OLS 斜率 = {CONST['ols_slope_median']:.3f}")
    log(f"     => pooled RMSE 由系统性偏置主导, 不能单独作为波形准确性指标。")
    log(f"     振幅压缩程度 (OLS 斜率): 未校正 {Z['ols_slope_median']:.3f} > "
        f"纯ML {B['ols_slope_median']:.3f} > 全特征 {A['ols_slope_median']:.3f}")

    d_rmse = B["rmse"] - A["rmse"]
    log(f"\n  === 纯 ML 对照结论 (与论文同一帧集与口径) ===")
    log(f"  物理先验增量: ΔRMSE = {d_rmse:+.3f} N·m "
        f"({100*d_rmse/A['rmse']:+.1f}% 相对 A)")
    log(f"  ΔMAE  = {B['mae']-A['mae']:+.3f} N·m")

    # ── 置换重要性 ──
    log(f"\n[5/5] 置换特征重要性 ({N_PERM} 次) ...")
    log("  主口径: 在拟合时未见过的 10% 留出子集上计算 (度量真实依赖)")
    imp_tr = permutation_importance(model_A, Ftr[imp_idx], ytr[imp_idx],
                                    n_repeats=N_PERM, random_state=RNG_SEED,
                                    n_jobs=1,
                                    scoring="neg_root_mean_squared_error")
    # 参照口径: 在拟合子集上计算 (度量记忆, 会显著高估)
    imp_fit = permutation_importance(model_A, Xa, ya, n_repeats=N_PERM,
                                     random_state=RNG_SEED, n_jobs=1,
                                     scoring="neg_root_mean_squared_error")
    imp_ev = permutation_importance(model_A, Fev, yev, n_repeats=N_PERM,
                                    random_state=RNG_SEED, n_jobs=1,
                                    scoring="neg_root_mean_squared_error")

    def rows(imp):
        out = []
        for i, nm in enumerate(FEATURE_NAMES):
            d = -imp.importances[i]
            out.append({"feature": nm, "index": i, "is_physics": i in PHYSICS_IDX,
                        "dRMSE_mean": float(d.mean()), "dRMSE_sd": float(d.std())})
        out.sort(key=lambda r: -r["dRMSE_mean"])
        return out

    r_tr, r_ev, r_fit = rows(imp_tr), rows(imp_ev), rows(imp_fit)
    log("\n  === 置换重要性 (留出 10% 子集, 真实依赖) ===\n")
    for r in r_tr:
        log(f"    {r['feature']:>20}: {r['dRMSE_mean']:+8.3f} ± {r['dRMSE_sd']:.3f}"
            + ("   <== 物理" if r["is_physics"] else ""))
    log("\n  === 置换重要性 (拟合子集, 参照: 含记忆成分) ===")
    for r in r_fit:
        log(f"    {r['feature']:>20}: {r['dRMSE_mean']:+8.3f} ± {r['dRMSE_sd']:.3f}"
            + ("   <== 物理" if r["is_physics"] else ""))
    log("\n  === 置换重要性 (留出受试者域 split0+1) ===")
    for r in r_ev:
        log(f"    {r['feature']:>20}: {r['dRMSE_mean']:+8.3f} ± {r['dRMSE_sd']:.3f}"
            + ("   <== 物理" if r["is_physics"] else ""))

    result = {
        "meta": {
            "purpose": "pure-ML control + permutation importance using the ENGINE's own feature construction",
            "why": ("train_correction_model.py builds omega/alpha from the RAW angle with np.gradient, "
                    "whereas biomech_engine.py:1396-1421 builds them from the FILTERED/smoothed angle "
                    "series. Training and inference therefore used different motion features."),
            "train_splits": TRAIN_SPLITS, "eval_splits": EVAL_SPLITS,
            "n_train_trials": int(n_tr), "n_eval_trials": int(n_ev),
            "n_train_frames": int(Ftr.shape[0]), "n_eval_frames": int(Fev.shape[0]),
            "n_eval_frames_kept": int(keep_ev.sum()),
            "feature_names": FEATURE_NAMES,
            "physics_feature_indices": PHYSICS_IDX,
            "split_seed": RNG_SEED, "n_perm_repeats": N_PERM,
        },
        "physics_baseline": Z,
        "published_model": P,
        "model_A_full_features": A,
        "model_B_pure_ml": B,
        "constant_predictor": CONST,
        "rmse_vs_waveform_caveat": {
            "constant_predictor_rmse": CONST["rmse"],
            "model_A_rmse": A["rmse"],
            "constant_beats_model_A_on_rmse": bool(CONST["rmse"] < A["rmse"]),
            "constant_wai": CONST["wai_mean"],
            "model_A_wai": A["wai_mean"],
            "interpretation": ("pooled RMSE is dominated by the systematic 39 N.m bias of the "
                               "uncorrected physical model, so a near-constant predictor attains "
                               "low RMSE without any waveform information. RMSE must therefore be "
                               "reported alongside WAI, per-trial OLS slope and peak amplitude."),
        },
        "pure_ml_control": {
            "delta_rmse_B_minus_A": float(d_rmse),
            "delta_rmse_pct": float(100 * d_rmse / A["rmse"]),
            "delta_mae": float(B["mae"] - A["mae"]),
            "physics_features_zeroed": [FEATURE_NAMES[i] for i in PHYSICS_IDX],
        },
        "permutation_importance_holdout_split": r_tr,
        "permutation_importance_fit_subset": r_fit,
        "permutation_importance_eval_subject": r_ev,
        "permutation_importance_meta": {
            "primary": "held-out 10% of the training corpus (not used for fitting)",
            "secondary": "fit subset (includes memorisation; reported for contrast)",
            "tertiary": "held-out subject domain split0+1 (feature distribution shift applies)",
            "n_repeats": N_PERM,
            "n_fit_frames": int(len(fit_idx)),
            "n_holdout_frames": int(len(imp_idx)),
        },
        "reproduction_check": {
            "engine_corrected_pooled_rmse": RMSE_ENGINE_POOLED,
            "paper_pooled_rmse": 24.533,
            "engine_corrected_trial_rmse_mean": float(per_trial.mean()),
            "engine_corrected_trial_rmse_sd": float(per_trial.std(ddof=1)),
            "engine_corrected_trial_n": int(per_trial.size),
            "paper_trial_level": {"mean": 26.779, "sd": 7.376, "n": 97},
            "reconstructed_published_model_pooled_rmse": P["rmse"],
            "all_match": bool(
                abs(RMSE_ENGINE_POOLED - 24.533) < 0.01
                and abs(per_trial.mean() - 26.779) < 0.01
                and int(per_trial.size) == 97
            ),
        },
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log(f"\n总耗时 {time.time()-t0:.0f}s -> {OUT_JSON}")


if __name__ == "__main__":
    main()
