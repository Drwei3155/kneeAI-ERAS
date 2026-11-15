#!/usr/bin/env python3
"""
膝关节角度估计管线精度验证实验
===================================
基于公开数据集（Human3.6M / KIT Whole-Body / OpenSim社区数据）验证
MediaPipe+YOLO 姿态估计 → 膝角计算 → 生物力学引擎的精度。

数据集适配：
  Human3.6M:   单目RGB + 动捕3D关节 → 帧级配对验证
  KIT WB:      RGB + mocap+IMU → 步态周期验证
  OpenSim .mot: 运动学数据 → 直接用角度序列验证生物力学引擎

输出：
  - 精度指标: RMSE, MAE, Pearson r, ICC(2,1), Bland-Altman bias
  - 论文用图表: 散点图、Bland-Altman图、误差分布直方图
  - 汇总JSON: validation_results.json

用法:
  python validate_on_public_dataset.py --dataset h36m --data_dir /path/to/h36m
  python validate_on_public_dataset.py --dataset opensim --data_dir /path/to/mot
  python validate_on_public_dataset.py --dataset kit --data_dir /path/to/KIT

引用文献（代码内引用）：
  - Liu et al. 2025, Front Bioeng Biotechnol 13:1573267 (2208例中国常模)
  - Ionescu et al. 2014, TPAMI 36(7):1325-1339 (Human3.6M)
  - Mandery et al. 2016, IEEE-RAS Humanoids (KIT Whole-Body)
  - Delp et al. 2007, IEEE Trans Biomed Eng 54(11):1940-1950 (OpenSim)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
import cv2
from scipy import stats
from scipy.signal import savgol_filter, resample
from scipy.interpolate import interp1d

# 确保项目根在 sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.geometry import knee_flexion_angle
from utils.signal_utils import savgol_window
from core.gait_analyzer import GaitPhaseDetector
from core.biomech_engine import BiomechEngine, BodySegmentParams, COMTracker, GRFEstimator

warnings.filterwarnings("ignore")


# ══════════════════════════════════════════════════════════════
#  数据集加载器（策略模式）
# ══════════════════════════════════════════════════════════════


class DatasetLoader:
    """基类：公开数据集加载器。

    每个子类需实现 load_sequences() → [SequenceData]
    """

    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        if not self.data_dir.exists():
            raise FileNotFoundError(f"数据集路径不存在: {self.data_dir}")

    def load_sequences(self) -> list:
        raise NotImplementedError


@dataclass
class SequenceData:
    """单个视频序列的分析数据容器。"""
    subject_id: str
    action: str
    video_path: str = ""
    # 视频级真值（来自数据集标注）
    gt_angles_deg: list = field(default_factory=list)           # 动捕/标注的角度序列
    gt_keypoints_3d: list = field(default_factory=list)         # 动捕3D关键点 (世界坐标)
    gt_grf_N: list = field(default_factory=list)                # 测力台GRF（如有）
    # 数据集元信息
    fps: float = 30.0
    body_height_cm: float = 170.0
    body_weight_kg: float = 70.0
    gender: str = "男"
    age: int = 40
    camera_params: dict = field(default_factory=dict)           # K, R, t (如有)
    # Health status for biomech engine
    weeks_post_op: float = 52.0  # default to "healthy recovered"
    surgery_type: str = "其他"


# ══════════════════════════════════════════════════════════════
#  Human3.6M 加载器
# ══════════════════════════════════════════════════════════════

class Human36MLoader(DatasetLoader):
    """Human3.6M 数据集加载器。

    数据集结构（预期）:
        data_dir/
            S1/
                Videos/
                    Walking.58860488.mp4
                    Walking 1.60457274.mp4
                    ...
            S5/ ...
            S6/ ...
            S7/ ...
            S8/ ...
            S9/ ...
            S11/ ...
            metadata.xml 或 annotations/

    H36M 包含 11 个受试者（S1, S5-S11），17 种动作。
    我们关注步行动作: "Walking", "WalkingDog", "WalkTogether"
    金标准: 3D 关节位置（MoCap），可从 annotations 提取膝角。
    """

    # H36M 中用于计算膝角的关键点索引 (COCO-like 映射)
    COCO_HIP = 11
    COCO_KNEE = 13
    COCO_ANKLE = 15

    WALKING_ACTIONS = ["Walking", "Walking 1", "WalkingDog", "WalkTogether"]

    def __init__(self, data_dir: str):
        super().__init__(data_dir)
        self._sequences = []
        self._scan()

    def _scan(self):
        """扫描数据集目录，找到所有步行动作视频和对应的标注。"""
        for subject_dir in sorted(self.data_dir.iterdir()):
            if not subject_dir.is_dir() or not subject_dir.name.startswith("S"):
                continue
            sid = subject_dir.name

            video_dir = subject_dir / "Videos"
            if not video_dir.exists():
                continue

            for video_file in sorted(video_dir.glob("*.mp4")):
                action = video_file.stem
                # 仅处理步行动作（可覆盖）
                if any(w in action for w in self.WALKING_ACTIONS):
                    self._sequences.append(SequenceData(
                        subject_id=sid,
                        action=action,
                        video_path=str(video_file),
                        fps=50.0,  # H36M 标准帧率
                        body_height_cm=175.0,  # 默认，可从metadata读取
                        body_weight_kg=70.0,
                    ))

        if not self._sequences:
            # 如果没找到步行动作，加载所有视频
            for subject_dir in sorted(self.data_dir.iterdir()):
                if not subject_dir.is_dir() or not subject_dir.name.startswith("S"):
                    continue
                sid = subject_dir.name
                video_dir = subject_dir / "Videos"
                if not video_dir.exists():
                    continue
                for video_file in sorted(video_dir.glob("*.mp4"))[:3]:  # 限3个
                    self._sequences.append(SequenceData(
                        subject_id=sid,
                        action=video_file.stem,
                        video_path=str(video_file),
                        fps=50.0,
                    ))

    def load_sequences(self) -> list:
        return self._sequences

    def load_gt_angles(self, seq: SequenceData) -> list:
        """从 H36M 3D 关节标注提取膝关节角度（金标准）。

        如果 annotations/ 目录存在，从中读取3D关键点并计算膝角。
        否则返回空列表（将跳过该序列的真值对比）。
        """
        ann_dir = self.data_dir / seq.subject_id / "MyPoseFeatures" / "D3_Positions"
        if not ann_dir.exists():
            # 尝试替代路径
            ann_dir = self.data_dir / seq.subject_id / "Poses" / "D3_Positions"
        if not ann_dir.exists():
            return []

        action_key = seq.action.replace(" ", "")
        for ann_file in ann_dir.glob("*.cdf") + ann_dir.glob("*.mat"):
            if action_key in ann_file.stem:
                try:
                    data = self._read_3d_positions(ann_file)
                    angles = self._compute_angles_from_3d(data)
                    return angles
                except Exception:
                    continue
        return []

    def _read_3d_positions(self, filepath: Path) -> np.ndarray:
        """读取 H36M 3D 位置数据。支持 .cdf (CDL) 和 .mat (HDF5) 格式。"""
        import scipy.io as sio
        try:
            mat = sio.loadmat(str(filepath))
            # 3D positions are usually stored as a struct
            for key in mat:
                if isinstance(mat[key], np.ndarray) and mat[key].ndim == 2:
                    if mat[key].shape[1] == 96:  # 32 joints × 3
                        return mat[key]
                    elif mat[key].shape[1] == 51:  # 17 joints × 3
                        return mat[key]
            # Fallback: first large ndarray
            for key in mat:
                if isinstance(mat[key], np.ndarray) and mat[key].size > 100:
                    return mat[key]
        except Exception:
            pass
        return np.array([])

    def _compute_angles_from_3d(self, positions_3d: np.ndarray) -> list:
        """从 3D 关节位置计算膝关节角度。"""
        if positions_3d.size == 0 or positions_3d.shape[1] < 51:
            return []
        n_frames = positions_3d.shape[0]
        angles = []
        for f in range(n_frames):
            frame = positions_3d[f]
            # 简化的17关节布局映射 (需要根据实际数据调整)
            hip   = np.array([frame[33], frame[34], frame[35]])
            knee  = np.array([frame[39], frame[40], frame[41]])
            ankle = np.array([frame[45], frame[46], frame[47]])
            if np.all(hip != 0) and np.all(knee != 0) and np.all(ankle != 0):
                v1 = hip - knee
                v2 = ankle - knee
                cos_theta = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
                angle = np.degrees(np.arccos(np.clip(cos_theta, -1.0, 1.0)))
                angles.append(float(angle))
            else:
                angles.append(0.0)
        return angles


# ══════════════════════════════════════════════════════════════
#  OpenSim .mot 加载器
# ══════════════════════════════════════════════════════════════

class OpenSimMOTLoader(DatasetLoader):
    """OpenSim .mot 运动学文件加载器。

    直接从 OpenSim 仿真数据中提取关节角度作为金标准，
    绕过了视频采集的需要。专门验证生物力学引擎的精度。

    数据集结构:
        data_dir/
            subject_001/
                walk.mot
                run.mot
                ...
            subject_002/
                ...
    """

    def __init__(self, data_dir: str):
        super().__init__(data_dir)
        self._sequences = []
        self._scan()

    def _scan(self):
        for mot_file in sorted(self.data_dir.rglob("*.mot")):
            self._sequences.append(SequenceData(
                subject_id=mot_file.parent.name,
                action=mot_file.stem,
                fps=30.0,
            ))
        # 同时检查标准 OpenSim Models 目录
        opensim_models = Path("C:/OpenSim 4.5/Models") if os.name == "nt" else Path("/opt/opensim/Models")
        if opensim_models.exists():
            for mot_file in sorted(opensim_models.rglob("*.mot")):
                self._sequences.append(SequenceData(
                    subject_id=f"opensim_{mot_file.parent.name}",
                    action=mot_file.stem,
                    fps=30.0,
                ))

    def load_sequences(self) -> list:
        return self._sequences

    @staticmethod
    def read_mot(filepath: str) -> dict:
        """读取 .mot 文件，返回 {col_name: [values]}。"""
        data = {}
        with open(filepath, "r") as f:
            lines = f.readlines()

        header_done = False
        col_names = []
        for line in lines:
            line = line.strip()
            if line == "endheader":
                header_done = True
                continue
            if not header_done:
                continue
            if not col_names:
                col_names = line.split("\t")
                for c in col_names:
                    data[c.strip()] = []
            else:
                vals = line.split("\t")
                for c, v in zip(col_names, vals):
                    try:
                        data[c.strip()].append(float(v))
                    except ValueError:
                        pass
        return data


# ══════════════════════════════════════════════════════════════
#  KIT Whole-Body 加载器
# ══════════════════════════════════════════════════════════════

class KITWBLoader(DatasetLoader):
    """KIT Whole-Body Human Motion Database 加载器。

    数据集包含: RGB视频 + MoCap（Vicon） + IMU数据。
    MoCap 提供的关节角度是金标准。

    数据集结构:
        data_dir/
            <subject>/
                <session>/
                    rgb/
                    mocap/
                    ...
    """

    def __init__(self, data_dir: str):
        super().__init__(data_dir)
        self._sequences = []
        self._scan()

    def _scan(self):
        for session_dir in sorted(self.data_dir.rglob("mocap")):
            parent = session_dir.parent
            rgb_dir = parent / "rgb"
            video_files = list(rgb_dir.glob("*.mp4")) + list(rgb_dir.glob("*.avi"))
            mot_files = list(session_dir.glob("*.csv")) + list(session_dir.glob("*.mot"))

            for vf in video_files:
                self._sequences.append(SequenceData(
                    subject_id=parent.parent.name if parent.parent != self.data_dir else "kit",
                    action=f"{parent.name}/{vf.stem}",
                    video_path=str(vf),
                    fps=100.0,  # KIT 帧率
                ))

    def load_sequences(self) -> list:
        return self._sequences


# ══════════════════════════════════════════════════════════════
#  通用视频加载器（任意MP4文件夹）
# ══════════════════════════════════════════════════════════════

class GenericVideoLoader(DatasetLoader):
    """通用视频加载器：扫描目录中的所有 .mp4/.avi/.mov 文件。

    用于没有标注的公共视频、YouTube下载的步态视频等。
    只能做管线内部一致性验证（不同引擎间对比），不能做金标准对比。
    """

    def __init__(self, data_dir: str):
        super().__init__(data_dir)
        self._sequences = []
        self._scan()

    def _scan(self):
        for ext in ["*.mp4", "*.avi", "*.mov"]:
            for vf in sorted(self.data_dir.rglob(ext)):
                self._sequences.append(SequenceData(
                    subject_id=vf.parent.name,
                    action=vf.stem,
                    video_path=str(vf),
                    fps=30.0,
                ))

    def load_sequences(self) -> list:
        return self._sequences


# ══════════════════════════════════════════════════════════════
#  精度指标计算
# ══════════════════════════════════════════════════════════════

def compute_metrics(predicted: np.ndarray, ground_truth: np.ndarray) -> dict:
    """计算所有精度指标。

    Args:
        predicted:   估计值数组
        ground_truth: 真值数组

    Returns:
        包含 RMSE, MAE, Pearson_r, R², ICC(2,1), Bland-Altman 的字典
    """
    pred = np.asarray(predicted, dtype=np.float64)
    gt   = np.asarray(ground_truth, dtype=np.float64)

    # 对齐长度
    min_len = min(len(pred), len(gt))
    pred = pred[:min_len]
    gt   = gt[:min_len]

    # 去除无效帧
    valid = (gt != 0) & (~np.isnan(gt)) & (~np.isnan(pred))
    pred = pred[valid]
    gt   = gt[valid]

    if len(pred) < 10:
        return {"error": "有效帧不足", "n_frames": len(pred)}

    n = len(pred)

    # 基础指标
    errors   = pred - gt
    rmse     = float(np.sqrt(np.mean(errors ** 2)))
    mae      = float(np.mean(np.abs(errors)))
    max_err  = float(np.max(np.abs(errors)))

    # Pearson 相关系数
    pearson_r, pearson_p = stats.pearsonr(pred, gt)

    # R² (决定系数)
    ss_res = np.sum(errors ** 2)
    ss_tot = np.sum((gt - np.mean(gt)) ** 2)
    r_squared = float(1 - ss_res / ss_tot) if ss_tot > 0 else 0.0

    # ICC(2,1) — 绝对一致性
    icc_val = _icc_2_1(pred, gt)

    # Bland-Altman
    mean_diff  = float(np.mean(errors))
    std_diff   = float(np.std(errors, ddof=1))
    loa_lower  = mean_diff - 1.96 * std_diff
    loa_upper  = mean_diff + 1.96 * std_diff

    # 按误差范围的百分比
    pct_within_5  = float(np.mean(np.abs(errors) < 5) * 100)
    pct_within_10 = float(np.mean(np.abs(errors) < 10) * 100)

    return {
        "n_frames":          n,
        "rmse_deg":          round(rmse, 3),
        "mae_deg":           round(mae, 3),
        "max_error_deg":     round(max_err, 3),
        "pearson_r":         round(pearson_r, 4),
        "pearson_p":         float(pearson_p),
        "r_squared":         round(r_squared, 4),
        "icc_2_1":           round(icc_val, 4),
        "bland_altman_mean": round(mean_diff, 3),
        "bland_altman_std":  round(std_diff, 3),
        "loa_95_lower":      round(loa_lower, 3),
        "loa_95_upper":      round(loa_upper, 3),
        "pct_within_5deg":   round(pct_within_5, 1),
        "pct_within_10deg":  round(pct_within_10, 1),
        "errors":            errors.tolist(),
        "predicted":         pred.tolist(),
        "ground_truth":      gt.tolist(),
    }


def _icc_2_1(x: np.ndarray, y: np.ndarray) -> float:
    """计算 ICC(2,1) — 绝对一致性，two-way random effects。

    ICC(2,1) = (MS_subjects - MS_error) / (MS_subjects + MS_error + (MS_raters - MS_error) / n)
    """
    n = len(x)
    if n < 2:
        return 0.0

    # 双因素方差分析
    data = np.column_stack([x, y])
    grand_mean = np.mean(data)
    ss_total = np.sum((data - grand_mean) ** 2)

    # 受试者间变异
    subject_means = np.mean(data, axis=1)
    ss_subjects = 2 * np.sum((subject_means - grand_mean) ** 2)

    # 评分者间(Rater)变异
    rater_means = np.mean(data, axis=0)
    ss_raters = n * np.sum((rater_means - grand_mean) ** 2)

    # 误差
    ss_error = ss_total - ss_subjects - ss_raters

    df_subjects = n - 1
    df_raters = 1
    df_error = (n - 1) * 1

    ms_subjects = ss_subjects / df_subjects if df_subjects > 0 else 0
    ms_raters = ss_raters / df_raters if df_raters > 0 else 0
    ms_error = ss_error / df_error if df_error > 0 else 0

    numerator = ms_subjects - ms_error
    denominator = ms_subjects + ms_error + (ms_raters - ms_error) / n
    if denominator == 0:
        return 0.0

    icc = numerator / denominator
    return float(np.clip(icc, 0.0, 1.0))


# ══════════════════════════════════════════════════════════════
#  分析管道
# ══════════════════════════════════════════════════════════════

class ValidationPipeline:
    """完整的验证管道。

    对每个序列：
      1) 初始化姿态引擎（MediaPipe / YOLO）
      2) 逐帧提取关键点和角度
      3) 步态分期检测
      4) 生物力学引擎计算肌力/力矩
      5) 与真值对比（如有）
    """

    def __init__(self, use_engine: str = "mediapipe",
                 model_complexity: int = 1,
                 enable_biomech: bool = True):
        self.use_engine = use_engine
        self.model_complexity = model_complexity
        self.enable_biomech = enable_biomech
        self._engine = None

    def _get_engine(self):
        if self._engine is None:
            if self.use_engine == "mediapipe":
                from core.mediapipe_vision import MediaPipeVisionEngine
                self._engine = MediaPipeVisionEngine(model_complexity=self.model_complexity)
            else:
                from core.vision_engine import VisionEngine
                self._engine = VisionEngine("models/yolo11n-pose.pt")
        return self._engine

    def run_sequence(self, seq: SequenceData) -> dict:
        """对单个序列运行完整分析管道。

        Returns:
            {
                "estimated_angles": [...],
                "keypoints_17": [...],
                "keypoints_33": [...],
                "foot_keypoints": [...],
                "gait_metrics": {...},
                "biomechanics": {...},
                "metrics_vs_gt": {...},  # 如果存在真值
            }
        """
        result = {
            "subject": seq.subject_id,
            "action": seq.action,
            "video_path": seq.video_path,
            "estimated_angles": [],
            "keypoints_17": [],
            "keypoints_33": [],
            "foot_keypoints": [],
        }

        engine = self._get_engine()
        engine.reset()

        if not seq.video_path or not os.path.exists(seq.video_path):
            return {**result, "error": "视频不存在"}

        cap = cv2.VideoCapture(seq.video_path)
        if not cap.isOpened():
            return {**result, "error": "无法打开视频"}

        fps_video = cap.get(cv2.CAP_PROP_FPS)
        if fps_video <= 0:
            fps_video = seq.fps

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            output = engine.process_frame(frame)
            if output is not None:
                result["estimated_angles"].append(output["angle"])
                kp = output["keypoints"]
                result["keypoints_17"].append(kp.tolist() if hasattr(kp, 'tolist') else kp)
                kp33 = output.get("keypoints_33")
                if kp33 is not None:
                    result["keypoints_33"].append(kp33.tolist() if hasattr(kp33, 'tolist') else kp33)
                fk = output.get("foot_keypoints")
                if fk is not None:
                    fk_serial = {}
                    for k, v in fk.items():
                        fk_serial[k] = v.tolist() if hasattr(v, 'tolist') else v
                    result["foot_keypoints"].append(fk_serial)
                else:
                    result["foot_keypoints"].append(None)

        cap.release()

        angles = result["estimated_angles"]
        if len(angles) < 10:
            return {**result, "error": f"有效帧不足: {len(angles)}"}

        # 步态分析
        result["gait_metrics"] = {}
        try:
            kps_arrays = [np.array(kp, dtype=np.float32) for kp in result["keypoints_17"]]
            gait_det = GaitPhaseDetector.from_keypoints(
                angles, fps_video, kps_arrays,
                body_height_cm=seq.body_height_cm,
            )
            result["gait_metrics"] = gait_det.get_gait_metrics()
        except Exception as e:
            result["gait_metrics"] = {"error": str(e)}

        # 生物力学引擎
        result["biomechanics"] = {}
        if self.enable_biomech and len(angles) > 6:
            try:
                patient = {
                    "weight": seq.body_weight_kg,
                    "height": seq.body_height_cm,
                    "age": seq.age,
                    "gender": seq.gender,
                    "weeks_post_op": seq.weeks_post_op,
                    "surgery_type": seq.surgery_type,
                }
                seg = BodySegmentParams(patient)
                bio_engine = BiomechEngine(seg, position="站立")

                frame_phases = result["gait_metrics"].get("frame_phases")
                gait_speed = result["gait_metrics"].get("gait_speed_ms")

                biomech = bio_engine.process(
                    angles_deg=angles,
                    fps=fps_video,
                    frame_phases=frame_phases,
                    gait_speed_ms=gait_speed,
                    keypoints_sequence=kps_arrays if 'kps_arrays' in dir() else None,
                )
                result["biomechanics"] = {
                    "peak_ext_torque": biomech.get("peak_ext_torque", 0),
                    "peak_flex_torque": biomech.get("peak_flex_torque", 0),
                    "rom": biomech.get("rom", 0),
                    "torq_max_quad": biomech.get("torq_max_quad", 0),
                    "torq_max_ham": biomech.get("torq_max_ham", 0),
                    "norm_percentile": biomech.get("norm_percentile", 0),
                    "spec_torque": biomech.get("spec_torque", 0),
                    "grf_peak_N": biomech.get("grf_peak_N", 0),
                    "grf_method": biomech.get("grf_method", ""),
                    "seg_summary": biomech.get("seg_summary", ""),
                }
            except Exception as e:
                result["biomechanics"] = {"error": str(e)}

        # 与真值对比（如果 ground truth 可用）
        result["metrics_vs_gt"] = {}
        if seq.gt_angles_deg and len(seq.gt_angles_deg) > 10:
            # 需要对齐估计角度和真值的时间序列
            if len(angles) > 10:
                # 时间序列长度对齐
                gt_aligned = _align_time_series(
                    np.array(seq.gt_angles_deg),
                    len(angles)
                )
                result["metrics_vs_gt"] = compute_metrics(
                    np.array(angles), gt_aligned
                )

        result["fps"] = fps_video
        result["n_frames"] = len(angles)
        return result


def _align_time_series(gt: np.ndarray, target_len: int) -> np.ndarray:
    """将真值序列重采样到与估计序列相同的长度。"""
    if len(gt) == target_len:
        return gt
    if len(gt) < 2:
        return np.zeros(target_len)
    x_orig = np.linspace(0, 1, len(gt))
    x_new  = np.linspace(0, 1, target_len)
    return interp1d(x_orig, gt, kind="linear", fill_value="extrapolate")(x_new)


# ══════════════════════════════════════════════════════════════
#  主实验
# ══════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="膝关节角度估计管线精度验证实验",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python validate_on_public_dataset.py --dataset h36m --data_dir D:/datasets/h36m
  python validate_on_public_dataset.py --dataset opensim --data_dir ./models/
  python validate_on_public_dataset.py --dataset generic --data_dir ./test_videos/
  python validate_on_public_dataset.py --dataset kit --data_dir ./KIT_WB/
  python validate_on_public_dataset.py --dataset opensim --data_dir . --synthetic
        """,
    )
    parser.add_argument("--dataset", choices=["h36m", "opensim", "kit", "generic"],
                       default="generic", help="数据集类型")
    parser.add_argument("--data_dir", required=True, help="数据集根目录路径")
    parser.add_argument("--engine", choices=["mediapipe", "yolo"],
                       default="mediapipe", help="姿态估计引擎")
    parser.add_argument("--output_dir", default="experiments/results",
                       help="输出目录（默认: experiments/results）")
    parser.add_argument("--max_sequences", type=int, default=0,
                       help="限制处理的最大序列数（0=全部）")
    parser.add_argument("--skip_biomech", action="store_true",
                       help="跳过生物力学计算（只做角度验证）")
    parser.add_argument("--synthetic", action="store_true",
                       help="使用合成测试数据（无数据集时）")
    parser.add_argument("--save_keypoints", action="store_true",
                       help="保存关键点序列到JSON")
    parser.add_argument("--seed", type=int, default=42,
                       help="随机种子（用于合成数据生成）")

    args = parser.parse_args()

    # 创建输出目录
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(exist_ok=True)

    print("=" * 65)
    print(" 膝关节角度估计管线精度验证实验")
    print(" 数据集类型:", args.dataset)
    print(" 引擎:", args.engine)
    print("=" * 65)

    # ── 1. 加载数据 ──
    np.random.seed(args.seed)

    if args.synthetic:
        loader = None
        sequences = [_generate_synthetic_sequence(i) for i in range(10)]
        print(f"\n[数据] 生成 10 个合成测试序列（用于管线功能验证）")
    else:
        loader_map = {
            "h36m": Human36MLoader,
            "opensim": OpenSimMOTLoader,
            "kit": KITWBLoader,
            "generic": GenericVideoLoader,
        }
        loader = loader_map[args.dataset](args.data_dir)
        sequences = loader.load_sequences()
        print(f"\n[数据] 扫描到 {len(sequences)} 个序列")

    if args.max_sequences > 0:
        sequences = sequences[:args.max_sequences]

    if not sequences:
        print("[错误] 未找到任何序列。请检查 --data_dir 路径。")
        print("  对于 H36M: --data_dir 应指向包含 S1/S5/... 子目录的顶层目录")
        print("  对于 OpenSim: --data_dir 应指向包含 .mot 文件的目录")
        print("  对于 generic: --data_dir 应指向包含 .mp4 文件的目录")
        print("  提示：可以用 --synthetic 生成合成测试数据。")
        sys.exit(1)

    # ── 2. 运行管道 ──
    pipeline = ValidationPipeline(
        use_engine=args.engine,
        enable_biomech=not args.skip_biomech,
    )

    all_results = []
    total_sequences = len(sequences)

    t_start = time.time()

    for idx, seq in enumerate(sequences):
        print(f"\n[{idx+1}/{total_sequences}] {seq.subject_id} / {seq.action}")

        # 如果有真值数据（如 .mot 文件），先读取
        if args.dataset == "opensim" and loader is not None:
            mot_file = None
            for f in Path(args.data_dir).rglob(f"{seq.action}.mot"):
                mot_file = f
                break
            if mot_file:
                mot_data = OpenSimMOTLoader.read_mot(str(mot_file))
                knee_angle_col = None
                for col in mot_data:
                    if "knee" in col.lower():
                        knee_angle_col = col
                        break
                if knee_angle_col:
                    seq.gt_angles_deg = mot_data[knee_angle_col]
                    print(f"  真值: {len(seq.gt_angles_deg)} 帧角度数据 (来自 .mot)")

        result = pipeline.run_sequence(seq)

        if "error" in result:
            print(f"  ⚠️ 跳过: {result['error']}")
            continue

        angles = result["estimated_angles"]
        print(f"  提取: {len(angles)} 帧, FPS={result['fps']:.1f}")

        metrics = result.get("metrics_vs_gt", {})
        if metrics and "error" not in metrics:
            print(f"  RMSE={metrics['rmse_deg']:.2f}°  "
                  f"MAE={metrics['mae_deg']:.2f}°  "
                  f"r={metrics['pearson_r']:.3f}  "
                  f"ICC={metrics['icc_2_1']:.3f}  "
                  f"<5°={metrics['pct_within_5deg']:.0f}%")

        if result.get("biomechanics") and "error" not in result["biomechanics"]:
            bm = result["biomechanics"]
            print(f"  力矩: 伸{bm['peak_ext_torque']:.1f}N·m  "
                  f"屈{bm['peak_flex_torque']:.1f}N·m  "
                  f"ROM={bm['rom']:.0f}°  "
                  f"GRF: {bm.get('grf_method','?')}")

        # 精简保存（去除大型数组以节省空间）
        save_result = {
            "subject": result["subject"],
            "action": result["action"],
            "n_frames": result["n_frames"],
            "fps": result["fps"],
            "metrics_vs_gt": result.get("metrics_vs_gt", {}),
            "biomechanics": result.get("biomechanics", {}),
            "gait_metrics": result.get("gait_metrics", {}),
        }
        if args.save_keypoints:
            save_result["estimated_angles"] = angles

        all_results.append(save_result)

    elapsed = time.time() - t_start
    print(f"\n{'=' * 65}")
    print(f" 完成！耗时 {elapsed:.1f}s ({elapsed/60:.1f}min)")
    print(f" 成功: {len(all_results)}/{total_sequences} 个序列")

    # ── 3. 汇总统计 ──
    metrics_list = [r["metrics_vs_gt"] for r in all_results
                    if r.get("metrics_vs_gt") and "error" not in r["metrics_vs_gt"]]

    aggregate = _compute_aggregate_metrics(metrics_list)
    aggregate["n_sequences"] = len(all_results)
    aggregate["n_with_gt"] = len(metrics_list)
    aggregate["engine"] = args.engine
    aggregate["dataset"] = args.dataset
    aggregate["elapsed_sec"] = round(elapsed, 1)
    aggregate["biomech_enabled"] = not args.skip_biomech

    # 生物力学汇总
    biomech_list = [r["biomechanics"] for r in all_results
                    if r.get("biomechanics") and "error" not in r["biomechanics"]]
    if biomech_list:
        aggregate["biomech_summary"] = {
            "n_samples": len(biomech_list),
            "mean_peak_ext_torque": round(np.mean([b["peak_ext_torque"] for b in biomech_list]), 2),
            "mean_peak_flex_torque": round(np.mean([b["peak_flex_torque"] for b in biomech_list]), 2),
            "mean_rom": round(np.mean([b["rom"] for b in biomech_list]), 1),
            "mean_norm_pct": round(np.mean([b.get("norm_percentile", 0) for b in biomech_list]), 1),
        }

    # 保存结果
    output_path = out_dir / "validation_results.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "aggregate": aggregate,
            "sequences": all_results,
            "config": {
                "dataset": args.dataset,
                "engine": args.engine,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
        }, f, ensure_ascii=False, indent=2)
    print(f"\n[保存] 完整结果 → {output_path}")

    # ── 4. 控制台输出汇总 ──
    print("\n" + "=" * 65)
    print("  汇总精度报告")
    print("=" * 65)

    if metrics_list:
        print(f"\n  有真值对比的序列: {len(metrics_list)}")
        print(f"  ┌──────────────────────┬──────────┐")
        print(f"  │ 指标                  │ 值       │")
        print(f"  ├──────────────────────┼──────────┤")
        print(f"  │ RMSE (加权平均)       │ {aggregate['rmse_weighted']:>7.2f}°│")
        print(f"  │ MAE  (均数)           │ {aggregate['mae_mean']:>7.2f}°│")
        print(f"  │ MAE  (标准差)         │ {aggregate['mae_std']:>7.2f}°│")
        print(f"  │ Pearson r (均数)      │ {aggregate['pearson_r_mean']:>8.4f} │")
        print(f"  │ ICC(2,1) (均数)       │ {aggregate['icc_mean']:>8.4f} │")
        print(f"  │ BA 偏差 (均数)        │ {aggregate['ba_bias_mean']:>7.2f}°│")
        print(f"  │ <5° 帧百分比          │ {aggregate['pct5_mean']:>6.1f}% │")
        print(f"  │ <10° 帧百分比         │ {aggregate['pct10_mean']:>6.1f}% │")
        print(f"  └──────────────────────┴──────────┘")

        # 发表建议
        print("\n  📝 发表建议：")
        if aggregate['rmse_weighted'] < 3:
            print("     ✅ 精度优秀（RMSE<3°），适合投 Journal of Biomechanics / Gait & Posture")
        elif aggregate['rmse_weighted'] < 6:
            print("     🟡 精度良好（RMSE " + f"{aggregate['rmse_weighted']:.1f}°" + "），适合投 Sensors / Frontiers")
        else:
            print("     🟠 精度一般，建议检查：相机角度、分辨率、关键点遮挡处理")
            print("        或改用 OpenSim .mot 对比模式（video→angles→biomech 全程验证）")

        if aggregate.get('icc_mean', 0) > 0.75:
            print(f"     ✅ ICC({aggregate['icc_mean']:.3f}) 达到良好一致性，可用于临床场景")

    else:
        print("\n  ⚠️ 无真值对比结果。")
        print("     提示：使用 --dataset opensim 加载 .mot 文件作为金标准，")
        print("          或将 H36M 标注数据放入正确路径。")

    print(f"\n 下一步：python experiments/generate_figures.py --results {output_path}")
    print("=" * 65)


def _compute_aggregate_metrics(metrics_list: list) -> dict:
    """汇总多个序列的指标。"""
    if not metrics_list:
        return {
            "rmse_weighted": 0, "mae_mean": 0, "mae_std": 0,
            "pearson_r_mean": 0, "icc_mean": 0, "ba_bias_mean": 0,
            "pct5_mean": 0, "pct10_mean": 0,
        }

    n_frames_list = [m["n_frames"] for m in metrics_list]
    total_frames = sum(n_frames_list)

    # 加权 RMSE
    rmse_weighted = np.sqrt(
        sum(m["rmse_deg"] ** 2 * m["n_frames"] for m in metrics_list) / total_frames
    ) if total_frames > 0 else 0

    mae_mean = np.mean([m["mae_deg"] for m in metrics_list])
    mae_std  = np.std([m["mae_deg"] for m in metrics_list])
    r_mean   = np.mean([m["pearson_r"] for m in metrics_list])
    icc_mean = np.mean([m["icc_2_1"] for m in metrics_list])
    ba_bias  = np.mean([abs(m["bland_altman_mean"]) for m in metrics_list])
    pct5   = np.mean([m["pct_within_5deg"] for m in metrics_list])
    pct10  = np.mean([m["pct_within_10deg"] for m in metrics_list])

    return {
        "rmse_weighted":   round(rmse_weighted, 3),
        "mae_mean":         round(mae_mean, 3),
        "mae_std":          round(mae_std, 3),
        "pearson_r_mean":   round(r_mean, 4),
        "icc_mean":         round(icc_mean, 4),
        "ba_bias_mean":     round(ba_bias, 3),
        "pct5_mean":        round(pct5, 1),
        "pct10_mean":       round(pct10, 1),
        "total_frames":     total_frames,
    }


# ══════════════════════════════════════════════════════════════
#  合成测试数据生成（无数据集时使用）
# ══════════════════════════════════════════════════════════════

def _generate_synthetic_sequence(idx: int) -> SequenceData:
    """生成模拟的步态数据用于管线功能测试。

    创建一个人造视频：在黑色背景上的移动骨架。
    长度为 3 个步态周期。
    """
    fps = 30.0
    duration = 3.0  # 3秒
    n_frames = int(fps * duration)
    t = np.linspace(0, duration, n_frames)

    # 步态周期（1Hz，约60步/分钟）
    gait_cycle = 1.0  # 一个步态周期=1秒

    # 膝关节角度：正弦波形模拟（支撑相伸直到摆动相屈曲）
    neutral = 5.0    # 中立位伸直 ~5°屈曲
    amplitude = 55.0  # 摆动相最大屈曲 ~60°

    # 双峰步态角度模式（更真实）
    angles = np.zeros(n_frames)
    for i in range(n_frames):
        phase = (t[i] % gait_cycle) / gait_cycle  # 0-1
        if phase < 0.62:  # 支撑相 (~62%)
            # 支撑相：小幅度屈曲（约5-15°）
            angles[i] = neutral + 10 * np.sin(np.pi * phase / 0.62)
        else:
            # 摆动相：大幅度屈曲（约5-60°）
            swing_phase = (phase - 0.62) / 0.38
            angles[i] = neutral + amplitude * np.sin(np.pi * swing_phase)

    seq = SequenceData(
        subject_id=f"synthetic_{idx:02d}",
        action="walking",
        fps=fps,
        body_height_cm=170.0 + np.random.randn() * 5,
        body_weight_kg=70.0 + np.random.randn() * 5,
        gender="男" if idx % 2 == 0 else "女",
        age=30 + idx * 5,
    )

    # 添加轻微噪声模拟真实测量
    noise_level = 1.0 + 0.5 * idx  # 不同序列不同噪声水平
    noisy_angles = angles + np.random.randn(n_frames) * noise_level
    seq.gt_angles_deg = angles.tolist()  # 无噪声版本作为"真值"

    # 生成合成视频
    temp_dir = Path("experiments/datasets/synthetic_videos")
    temp_dir.mkdir(parents=True, exist_ok=True)
    video_path = str(temp_dir / f"synth_{idx:02d}.mp4")

    if not os.path.exists(video_path):
        _render_synthetic_video(video_path, n_frames, fps, idx)

    seq.video_path = video_path
    return seq


def _render_synthetic_video(filepath: str, n_frames: int, fps: float, seed: int):
    """渲染合成人影视频。"""
    np.random.seed(seed)
    w, h = 640, 480

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    writer = cv2.VideoWriter(filepath, fourcc, fps, (w, h))

    for i in range(n_frames):
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:] = (40, 40, 40)  # 深灰背景

        # 简单骨架（坐标随步态周期变化）
        phase = i / n_frames * 3.0  # 3个步态周期
        knee_angle = 50 * np.sin(2 * np.pi * phase) + 10

        # 用简单几何表示人体（圆+线）
        hip_y = h // 3
        knee_y = hip_y + 120
        ankle_y = knee_y + 120
        # 膝关节角度影响踝关节前后位置
        ankle_shift = int(30 * np.sin(np.radians(knee_angle)))

        cx = w // 2
        # 骨骼线
        cv2.line(frame, (cx, hip_y), (cx, knee_y), (0, 200, 255), 3)
        cv2.line(frame, (cx, knee_y), (cx + ankle_shift, ankle_y), (0, 200, 255), 3)
        # 关节圆
        cv2.circle(frame, (cx, knee_y), 6, (0, 140, 255), -1)

        writer.write(frame)

    writer.release()


# ══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    main()
