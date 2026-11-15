#!/usr/bin/env python3
"""
proof_ml_correction.py — ML校正模型快速验证
==============================================
在 AB06 数据上训练轻量级模型（角度→力矩），
验证从运动学直接预测膝力矩能否达到 r > 0.70。
为"物理学引导的轻量级校正模型"提供数据支撑。
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

N_JOBS = -1


def load_trial_data(trial_dir: Path, flip_gt: bool = True):
    """加载单个 trial 的运动学和动力学数据。"""
    kin_files = sorted(trial_dir.glob("*kinematics*.csv"))
    dyn_files = sorted(trial_dir.glob("*dynamics*.csv"))
    if not kin_files or not dyn_files:
        return None

    df_kin = pd.read_csv(kin_files[0])
    df_dyn = pd.read_csv(dyn_files[0])

    # 检查必需列
    req_cols = ["time", "knee_angle_r"]
    if not all(c in df_kin.columns for c in req_cols):
        return None
    if "knee_angle_r" not in df_dyn.columns:
        return None

    t = df_kin["time"].values
    angle = df_kin["knee_angle_r"].values

    # 从动力学文件读取力矩 (OpenSim 格式: flexor positive)
    torque_raw = df_dyn["knee_angle_r"].values

    # OpenSim → 临床约定 (extensor positive)
    if flip_gt:
        torque = -torque_raw
    else:
        torque = torque_raw

    # 对齐到运动学时间轴
    t_dyn = df_dyn["time"].values
    if len(t_dyn) > 1:
        torque_aligned = np.interp(t, t_dyn, torque)
    else:
        torque_aligned = torque

    min_len = min(len(t), len(angle), len(torque_aligned))
    t = t[:min_len]
    angle = angle[:min_len]
    torque_aligned = torque_aligned[:min_len]

    # 角速度 (有限差分)
    dt = np.mean(np.diff(t)) if len(t) > 1 else 0.005
    omega = np.gradient(angle, dt)

    # 角加速度
    alpha = np.gradient(omega, dt)

    # 可选: 读取髋/踝角度
    hip_angle = df_kin.get("hip_flexion_r", pd.Series(np.zeros(len(t)))).values[:min_len]
    ankle_angle = df_kin.get("ankle_angle_r", pd.Series(np.zeros(len(t)))).values[:min_len]

    return {
        "trial_id": trial_dir.name,
        "t": t,
        "angle": angle,
        "omega": omega,
        "alpha": alpha,
        "hip_angle": hip_angle,
        "ankle_angle": ankle_angle,
        "torque": torque_aligned,
        "n_frames": len(t),
    }


def make_features(data: dict) -> np.ndarray:
    """从运动学数据构建特征矩阵。

    特征设计基于:
    - Winter (2009) Ch.7: 关节力矩与角度、角速度的非线性关系
    - Mundt et al. (2020): 从运动学预测力矩的特征集
    """
    a = data["angle"]
    o = data["omega"]
    al = data["alpha"]
    h = data["hip_angle"]
    an = data["ankle_angle"]

    features = np.column_stack([
        a,                          # 膝角度
        np.sin(np.radians(a)),      # 非线性: sin(角度)
        np.cos(np.radians(a)),      # 非线性: cos(角度)
        o,                          # 角速度
        np.abs(o),                  # 速度绝对值
        o * np.sign(a + 1e-6),      # 速度×角度方向 (向心/离心)
        al,                         # 角加速度
        h,                          # 髋角度 (姿态上下文)
        an,                         # 踝角度 (姿态上下文)
        a * o * 0.01,               # 交互项: 角度×速度
    ])
    return features


def main():
    parser = argparse.ArgumentParser(description="ML校正模型快速验证")
    parser.add_argument("--data_dir", type=str, required=True,
                        help="trial 数据目录 (包含 trial_* 子目录)")
    parser.add_argument("--model", type=str, default="ridge",
                        choices=["ridge", "rf", "gbm"],
                        help="模型类型: ridge=Ridge回归, rf=随机森林, gbm=梯度提升")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    trial_dirs = sorted(data_dir.iterdir())
    trial_dirs = [d for d in trial_dirs if d.is_dir()]

    print(f"\n{'='*65}")
    print(f"  ML校正模型快速验证")
    print(f"  数据: {data_dir} ({len(trial_dirs)} trials)")
    print(f"  模型: {args.model}")
    print(f"{'='*65}")

    # ── 加载所有 trial ──
    all_data = []
    skipped = 0
    for td in trial_dirs:
        d = load_trial_data(td)
        if d is None or d["n_frames"] < 50:
            skipped += 1
            continue
        all_data.append(d)

    n_trials = len(all_data)
    print(f"  成功加载: {n_trials} trials (跳过 {skipped} 个)")

    if n_trials < 3:
        print("  错误: trial 数量不足")
        return

    # ── 按 trial 留一法交叉验证 ──
    from sklearn.linear_model import Ridge
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.metrics import r2_score
    from scipy import stats

    model_map = {
        "ridge": lambda: Ridge(alpha=10.0),
        "rf": lambda: RandomForestRegressor(n_estimators=30, max_depth=5,
                                            n_jobs=N_JOBS, random_state=42),
        "gbm": lambda: GradientBoostingRegressor(n_estimators=60, max_depth=4,
                                                  learning_rate=0.2, random_state=42,
                                                  subsample=0.5),
    }

    all_true = []
    all_pred = []
    trial_r = []
    trial_rmse = []

    print(f"\n  ─── 留一 Trial 交叉验证 ───\n")

    for test_idx in range(n_trials):
        # 训练集: 除 test_idx 外的所有 trial
        X_train_list = []
        y_train_list = []
        for i in range(n_trials):
            if i == test_idx:
                continue
            X_train_list.append(make_features(all_data[i]))
            y_train_list.append(all_data[i]["torque"])

        X_train = np.vstack(X_train_list)
        y_train = np.concatenate(y_train_list)

        # 测试集
        test = all_data[test_idx]
        X_test = make_features(test)
        y_true = test["torque"]

        # 训练
        model = model_map[args.model]()
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)

        # 评估
        r_test, _ = stats.pearsonr(y_pred, y_true)
        rmse = np.sqrt(np.mean((y_pred - y_true)**2))
        trial_r.append(r_test)
        trial_rmse.append(rmse)

        all_true.extend(y_true.tolist())
        all_pred.extend(y_pred.tolist())

        if test_idx < 5 or (test_idx + 1) % 10 == 0:
            print(f"  Trial {test['trial_id']:>8}: "
                  f"r={r_test:.4f}, RMSE={rmse:.1f} N·m, "
                  f"帧数={test['n_frames']}")

    # ── 总体指标 ──
    mean_r = np.mean(trial_r)
    std_r = np.std(trial_r)
    mean_rmse = np.mean(trial_rmse)
    std_rmse = np.std(trial_rmse)
    r_overall, _ = stats.pearsonr(all_true, all_pred)
    r2 = r2_score(all_true, all_pred)

    print(f"\n  ─── 汇总结果 ───")
    print(f"  模型: {args.model}, {n_trials}-fold 留一验证")
    print(f"  Pearson r: {mean_r:.4f} ± {std_r:.4f}")
    print(f"  总体 r:    {r_overall:.4f}")
    print(f"  R²:        {r2:.4f}")
    print(f"  RMSE:      {mean_rmse:.1f} ± {std_rmse:.1f} N·m")
    print(f"  正相关trial占比: {np.mean(np.array(trial_r) > 0.5)*100:.1f}% (r>0.5)")
    print(f"  强正相关trial占比: {np.mean(np.array(trial_r) > 0.7)*100:.1f}% (r>0.7)")

    # ── 结论 ──
    print(f"\n  ─── 结论 ───")
    if mean_r > 0.7:
        print(f"  ✅ ML校正模型可从角度序列可靠预测膝力矩")
        print(f"  → 建议开发 BiomechEngine Lite (物理+ML混合模型)")
    elif mean_r > 0.5:
        print(f"  ⚠️ ML校正模型效果中等，可能需要更丰富的特征")
        print(f"  → 建议增加 GRF 方向估计特征或上下文窗口")
    else:
        print(f"  ❌ ML校正模型效果不佳，需要重新设计特征集")
        print(f"  → 建议引入更多物理约束或深层时序模型")


if __name__ == "__main__":
    main()
