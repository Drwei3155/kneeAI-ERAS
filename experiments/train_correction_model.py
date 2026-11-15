#!/usr/bin/env python3
"""
train_correction_model.py — 训练 GBM 力矩残差校正模型
======================================================
在平地步行数据上训练梯度提升树，学习纯物理模型（BiomechEngine）
残差（金标准力矩 - 物理估算力矩），用于混合模型推理。

数据筛选（有文献依据）:
  - 仅平地步行 (levelground)，排除 treadmill/ramp/stair
    依据: Murray 1969, Lee & Hidler 2008 — treadmill 与 overground 膝关节力矩不同
  - 峰值膝力矩 < 150 N·m (Winter 2009: 步行 ~0.5-1.0 N·m/kg)
  - 膝 ROM 20-85° (Perry 2010: 正常步态 ROM 30-70°)

输出: core/models/gbm_correction.pkl
文献: [6] Mundt 2020, [7] Kanko 2021, [1] Winter 2009
"""
from __future__ import annotations

import argparse
import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.biomech_engine import BiomechEngine, BodySegmentParams


# ── 筛选阈值 (文献依据) ──
MAX_PEAK_TORQUE = 150   # N·m, Winter 2009: 步行膝力矩 < ~1.0 N·m/kg
MIN_ROM = 20            # deg, Perry 2010: 正常步态膝 ROM 下限
MAX_ROM = 85            # deg, 排除深蹲等高 ROM 活动


def load_and_process_trial(trial_dir: Path, engine: BiomechEngine, patient: dict):
    """加载单个 trial，运行物理引擎，返回特征与残差。

    返回 None 表示该 trial 不符合筛选条件或数据无效。
    """
    kin_files = sorted(trial_dir.glob("*kinematics*.csv"))
    dyn_files = sorted(trial_dir.glob("*dynamics*.csv"))
    if not kin_files or not dyn_files:
        return None

    df_kin = pd.read_csv(kin_files[0])
    df_dyn = pd.read_csv(dyn_files[0])

    if "knee_angle_r" not in df_kin.columns or "knee_angle_r" not in df_dyn.columns:
        return None

    angle = df_kin["knee_angle_r"].values
    t = df_kin["time"].values
    fps = 1.0 / max(np.mean(np.diff(t)), 0.0001)

    # ── GT力矩 (OpenSim → 临床约定: extensor positive) ──
    # 参考: OpenSim gait2392 — knee_angle_r 正方向=屈曲,
    # 正力矩=屈肌, 负力矩=伸肌; BiomechEngine 用临床约定(伸肌正)
    torque_gt = -df_dyn["knee_angle_r"].values

    # ── 筛选1: 峰值膝力矩 (Winter 2009) ──
    peak_gt = float(np.max(np.abs(torque_gt)))
    if peak_gt > MAX_PEAK_TORQUE:
        return None

    # ── 筛选2: 膝 ROM (Perry 2010) ──
    rom = float(np.max(angle) - np.min(angle))
    if rom < MIN_ROM or rom > MAX_ROM:
        return None

    # 髋/踝角（用于GBM特征，需与实际推理时一致）
    hip_angle_raw = df_kin.get("hip_flexion_r", pd.Series(np.zeros(len(df_kin)))).values
    ankle_angle_raw = df_kin.get("ankle_angle_r", pd.Series(np.zeros(len(df_kin)))).values

    # 运行物理引擎（传入髋/踝角，保证GBM特征对齐）
    bio = engine.process(
        angles_deg=angle.tolist(),
        fps=fps,
        frame_phases=None,
        gait_speed_ms=1.2,
        hip_angles_deg=hip_angle_raw.tolist(),
        ankle_angles_deg=ankle_angle_raw.tolist(),
    )

    m_net = np.array(bio["torque_net"])  # 伸肌正/屈肌负 (临床约定)
    grf_est = np.array(bio.get("grf_vertical", [0]))

    # 对齐
    min_len = min(len(m_net), len(torque_gt), len(angle))
    m_net = m_net[:min_len]
    torque_gt = torque_gt[:min_len]
    angle = angle[:min_len]
    t = t[:min_len]
    grf_est = grf_est[:min_len] if len(grf_est) == min_len else np.zeros(min_len)

    # 过滤无效值
    mask = ~np.isnan(m_net) & ~np.isnan(torque_gt)
    m_net = m_net[mask]
    torque_gt = torque_gt[mask]
    angle = angle[mask]
    t = t[mask]
    grf_est = grf_est[mask]

    if len(m_net) < 20:
        return None

    # 角速度/加速度
    dt = np.mean(np.diff(t)) if len(t) > 1 else 0.005
    omega = np.gradient(angle, dt)
    alpha = np.gradient(omega, dt)

    # 上下文特征 (髋/踝, 与传入 engine.process 一致)
    hip_angle = hip_angle_raw[mask][:min_len]
    ankle_angle = ankle_angle_raw[mask][:min_len]

    # 残差 = GT - 物理估算
    residual = torque_gt - m_net

    # ── 扩增特征 (15个) ──
    sin_angle = np.sin(np.radians(angle))
    cos_angle = np.cos(np.radians(angle))
    omega_abs = np.abs(omega)
    omega_sign = np.sign(omega + 1e-6)           # 运动方向: 正=屈曲, 负=伸展
    sin_2angle = np.sin(2 * np.radians(angle))    # 股四头肌力-角曲线
    vel_pos = omega / (1.0 + np.abs(angle) / 30.0) # 速度-位置耦合, 摆动相标志

    return {
        "trial_path": str(trial_dir.relative_to(trial_dir.parent.parent)),
        "features": np.column_stack([
            angle,
            sin_angle,
            cos_angle,
            omega,
            omega_abs,
            omega * np.sign(angle + 1e-6),  # 速度*位置方向 (原特征)
            alpha,
            hip_angle,
            ankle_angle,
            angle * omega * 0.01,
            m_net,                  # 物理模型输出
            grf_est * 0.01,         # GRF 估算值
            omega_sign,             # 屈曲/伸展方向 (新)
            sin_2angle,             # 力角曲线 (新)
            vel_pos,                # 速度-位置耦合 (新)
        ]),
        "residual": residual,
        "m_net": m_net,
        "torque_gt": torque_gt,
        "n": len(m_net),
        "peak_gt": peak_gt,
        "rom": rom,
    }


def collect_trial_dirs(data_roots, skip_treadmill=True):
    """递归收集所有 trial 子目录，可选跳过 treadmill 和 ramp。

    依据: Murray 1969, Lee & Hidler 2008 — treadmill 膝关节力学与 overground 不同。
    Ramp 排除依据: Lay et al. 2006 — 坡道行走膝力矩显著增大。
    """
    all_trials = []
    skip_keywords = []
    if skip_treadmill:
        # 仅跳过 treadmill 和 ramp (非平地步行)
        # 注意: 不再硬编码排除 split2/3/4；训练/评估划分由 --data_dir 精确控制
        skip_keywords = ["AB07_split5", "treadmill", "ramp"]
        print("[自动] 跳过 treadmill/ramp 数据 (仅平地步行)")
    elif skip_keywords is None:
        skip_keywords = []

    for root in data_roots:
        root = Path(root)
        if not root.exists():
            print(f"  ⚠️ 数据目录不存在: {root}")
            continue

        # 跳过不需要的子目录
        for subdir in sorted(root.glob("*/")):
            if subdir.is_dir():
                should_skip = any(kw in str(subdir) for kw in skip_keywords)
                if not should_skip:
                    for td in sorted(subdir.glob("trial_*")):
                        if td.is_dir():
                            all_trials.append(td)

        # 也扫描直接子目录的 trial_*
        for td in sorted(root.glob("trial_*")):
            if td.is_dir():
                all_trials.append(td)

    return all_trials


def main():
    parser = argparse.ArgumentParser(description="训练 GBM 力矩残差校正模型")
    parser.add_argument("--data_dir", type=str, action="append",
                        help="trial 数据目录 (可多次使用)")
    parser.add_argument("--output", type=str,
                        default="core/models/gbm_correction.pkl",
                        help="模型输出路径")
    parser.add_argument("--include_treadmill", action="store_true",
                        help="包含 treadmill 数据 (默认排除)")
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not args.data_dir:
        default_dirs = [
            PROJECT_ROOT / "experiments/results/run_addbiomech/ab06_trials",
            PROJECT_ROOT / "experiments/results/run_addbiomech/ab07_trials",
        ]
        data_roots = [str(d) for d in default_dirs if d.exists()]
        if not data_roots:
            print("❌ 未指定 --data_dir，默认路径也不存在。")
            sys.exit(1)
        print(f"[自动] 使用默认数据路径")
    else:
        data_roots = args.data_dir

    trial_dirs = collect_trial_dirs(data_roots, skip_treadmill=not args.include_treadmill)

    # 初始化引擎 (使用 AB06 典型患者参数)
    patient = {
        "weight": 74.8, "height": 180.0, "age": 28,
        "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他",
    }
    seg = BodySegmentParams(patient)
    engine = BiomechEngine(seg, position="站立")

    # 遍历所有 trial
    feature_list = []
    residual_list = []
    trial_info = []
    skipped_torque = 0
    skipped_rom = 0
    skipped_other = 0

    print(f"加载 {len(trial_dirs)} trials ...")
    for td in trial_dirs:
        result = load_and_process_trial(td, engine, patient)
        if result is not None:
            feature_list.append(result["features"])
            residual_list.append(result["residual"])
            trial_info.append(result)
            print(f"  {result['trial_path']:>40}: {result['n']:5d}f, "
                  f"ROM={result['rom']:.0f}°, peak_GT={result['peak_gt']:.0f} N·m, "
                  f"residual std={result['residual'].std():.1f}")
        elif td.exists():
            # 判断跳过原因
            try:
                kin_files = sorted(td.glob("*kinematics*.csv"))
                dyn_files = sorted(td.glob("*dynamics*.csv"))
                if kin_files and dyn_files:
                    df_kin = pd.read_csv(kin_files[0])
                    df_dyn = pd.read_csv(dyn_files[0])
                    angle = df_kin["knee_angle_r"].values
                    torque_gt = -df_dyn["knee_angle_r"].values
                    rom = float(np.max(angle) - np.min(angle))
                    peak = float(np.max(np.abs(torque_gt)))
                    if rom < MIN_ROM or rom > MAX_ROM:
                        skipped_rom += 1
                        print(f"  {td.name:>10}: ✗ ROM={rom:.0f}° 不在 [{MIN_ROM},{MAX_ROM}]")
                    elif peak > MAX_PEAK_TORQUE:
                        skipped_torque += 1
                        print(f"  {td.name:>10}: ✗ peak_GT={peak:.0f} > {MAX_PEAK_TORQUE} N·m")
                    else:
                        skipped_other += 1
                        print(f"  {td.name:>10}: ✗ 数据读取失败")
                else:
                    skipped_other += 1
            except Exception:
                skipped_other += 1

    X = np.vstack(feature_list)
    y = np.concatenate(residual_list)

    print(f"\n训练样本: {len(y):,}")
    print(f"特征维度: {X.shape[1]}")
    print(f"有效 trial: {len(trial_info)}")
    print(f"跳过: peak_GT={skipped_torque}, ROM={skipped_rom}, other={skipped_other}")
    print(f"残差范围: [{y.min():.1f}, {y.max():.1f}]")
    print(f"残差均值: {y.mean():.2f}")

    # ── 训练 (HistGradientBoosting 或传统 GBM fallback) ──
    from sklearn.model_selection import train_test_split
    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.10, random_state=42
    )

    try:
        model = HistGradientBoostingRegressor(
            max_iter=200,
            max_depth=6,
            learning_rate=0.05,
            min_samples_leaf=5,
            l2_regularization=0.1,
            early_stopping=True,
            validation_fraction=0.1,
            n_iter_no_change=15,
            random_state=42,
            verbose=0,
        )
        print(f"\n训练 HistGradientBoostingRegressor ({X_train.shape[0]:,} train / {X_val.shape[0]:,} val) ...")
        model.fit(X_train, y_train)
        print(f"训练完成。最终迭代: {model.n_iter_}")
    except Exception:
        print("HistGB 不可用，回退到传统 GBM ...")
        model = GradientBoostingRegressor(
            n_estimators=120,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.7,
            min_samples_leaf=5,
            random_state=42,
        )
        model.fit(X_train, y_train)

    # 验证集精度 (无偏估计)
    y_val_pred = model.predict(X_val)
    from scipy import stats
    r_val, _ = stats.pearsonr(y_val_pred, y_val)
    rmse_val = np.sqrt(np.mean((y_val_pred - y_val)**2))
    print(f"验证集 (10% hold-out): r={r_val:.4f}, RMSE={rmse_val:.1f} N·m")

    # 全训练集精度
    y_pred = model.predict(X)
    r, _ = stats.pearsonr(y_pred, y)
    rmse = np.sqrt(np.mean((y_pred - y)**2))
    print(f"全训练集: r={r:.4f}, RMSE={rmse:.1f} N·m")

    # 保存模型
    with open(output_path, "wb") as f:
        pickle.dump({
            "model": model,
            "feature_names": [
                "angle", "sin(angle)", "cos(angle)",
                "omega", "|omega|", "omega*sign(omega)",
                "alpha", "hip_angle", "ankle_angle",
                "angle*omega/100", "M_net", "GRF/100",
                "omega_direction", "sin(2*angle)", "vel_pos",
            ],
            "n_trials": len(trial_info),
            "n_samples": len(y),
            "n_val_samples": len(y_val),
            "training_r": float(r),
            "training_rmse": float(rmse),
            "validation_r": float(r_val),
            "validation_rmse": float(rmse_val),
            "data_filter": {
                "activity": "levelground walking only (excl. treadmill/ramp/stair)",
                "max_peak_torque_Nm": MAX_PEAK_TORQUE,
                "rom_range_deg": [MIN_ROM, MAX_ROM],
                "references": [
                    "Murray et al. 1969 — treadmill vs overground gait differences",
                    "Lee & Hidler 2008 (J Biomech) — knee moments differ treadmill vs overground",
                    "Winter 2009 — walking knee moment < 1.0 N·m/kg",
                    "Perry & Burnfield 2010 — level walking knee ROM 30-70 deg",
                ],
            },
            "references": [
                "Mundt et al. 2020 (DOI: 10.1016/j.jbiomech.2020.109860)",
                "Kanko et al. 2021 (DOI: 10.1016/j.jbiomech.2021.110314)",
                "Winter 2009 (DOI: 10.1002/9780470549148)",
            ],
        }, f)

    print(f"\n模型已保存: {output_path.resolve()}")
    print(f"  大小: {output_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
