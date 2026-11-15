"""
fusion_engine.py — 2D-3D 角度融合引擎

通过多视角关键点融合提高膝关节屈曲角度估算精度：
1. 双视图（正面+侧面）时：基于置信度的加权融合
2. 仅侧视图时：直接使用，附质量标记
3. 仅前视图时：透视校正（补偿矢状面外旋转引起的前缩短）
4. 所有模式：时间平滑约束
"""
from __future__ import annotations
import numpy as np
from typing import Optional, List, Tuple


from utils.constants import (
    LEFT_HIP, RIGHT_HIP, LEFT_SHOULDER, RIGHT_SHOULDER,
    NOSE, LEFT_EYE, RIGHT_EYE, LEFT_ANKLE, RIGHT_ANKLE,
    LEFT_KNEE, RIGHT_KNEE, EXPECTED_HIP_WIDTH_RATIO,
    EXPECTED_SHOULDER_WIDTH_RATIO,
)
# ─── COCO 别名（兼容旧代码） ──────────────────────────────
COCO_HIP_LEFT = LEFT_HIP
COCO_HIP_RIGHT = RIGHT_HIP
COCO_SHOULDER_LEFT = LEFT_SHOULDER
COCO_SHOULDER_RIGHT = RIGHT_SHOULDER
COCO_NOSE = NOSE
COCO_LEFT_EYE = LEFT_EYE
COCO_RIGHT_EYE = RIGHT_EYE
COCO_LEFT_ANKLE = LEFT_ANKLE
COCO_RIGHT_ANKLE = RIGHT_ANKLE
COCO_LEFT_KNEE = LEFT_KNEE
COCO_RIGHT_KNEE = RIGHT_KNEE
# 兼容另一套命名约定（代码中引用为 COCO_KNEE_LEFT 而非 COCO_LEFT_KNEE）
COCO_KNEE_LEFT = LEFT_KNEE
COCO_KNEE_RIGHT = RIGHT_KNEE
COCO_ANKLE_LEFT = LEFT_ANKLE
COCO_ANKLE_RIGHT = RIGHT_ANKLE


def _valid_kp(kp: np.ndarray, idx: int) -> bool:
    """检查关键点是否有效（x>0 且 y>0）。"""
    return 0 <= idx < len(kp) and kp[idx, 0] > 0 and kp[idx, 1] > 0


def _distance(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a - b))


# ══════════════════════════════════════════════════════════════
#  PerspectiveEstimator — 从关键点几何估计拍摄角度
# ══════════════════════════════════════════════════════════════
class PerspectiveEstimator:
    """
    从关键点几何结构估计摄像头-被摄者矢状面角度，无需标定。
    基于 Winter 2009 人体测量学常数 (髋宽/身高=0.185, 肩宽/身高=0.225)。

    原理：
    - 正面拍摄时，髋宽/肩宽在图像上最大
    - 侧面拍摄时，髋宽/肩宽在图像上最小（趋于0）
    - 实际髋宽与预期髋宽的比率 → 拍摄角度 theta = arccos(ratio)
    - 默认角度 45° 为贝叶斯先验 (无任何信息时的不确定性最大估计)
    """

    def __init__(self):
        self._history: List[float] = []

    def estimate_camera_angle(self, keypoints: np.ndarray,
                              height_cm: float = 170.0) -> float:
        """
        估计矢状面摄像头角度（度）。

        返回: theta 度数 [0, 90]
            0   = 完美矢状面（正侧面）
            90  = 正面
        """
        # 使用髋宽比率估计
        kp = keypoints
        if _valid_kp(kp, COCO_HIP_LEFT) and _valid_kp(kp, COCO_HIP_RIGHT):
            measured_hip_width = _distance(kp[COCO_HIP_LEFT], kp[COCO_HIP_RIGHT])
            expected_hip_width = height_cm * EXPECTED_HIP_WIDTH_RATIO
            ratio = measured_hip_width / expected_hip_width if expected_hip_width > 0 else 0
        elif _valid_kp(kp, COCO_SHOULDER_LEFT) and _valid_kp(kp, COCO_SHOULDER_RIGHT):
            measured_shoulder_width = _distance(kp[COCO_SHOULDER_LEFT], kp[COCO_SHOULDER_RIGHT])
            expected_shoulder_width = height_cm * EXPECTED_SHOULDER_WIDTH_RATIO
            ratio = measured_shoulder_width / expected_shoulder_width if expected_shoulder_width > 0 else 0
        else:
            # 无髋部或肩部关键点，用历史平均值或默认值
            if self._history:
                return float(np.median(self._history))
            return 45.0  # 默认假设45度角

        # ratio=1 → 正面(90°)，ratio≈0 → 侧面(0°)
        # 限制ratio到合理范围，避免asin域错误
        ratio = np.clip(ratio, 0.0, 1.0)
        theta_deg = float(np.degrees(np.arccos(ratio)))
        theta_deg = np.clip(theta_deg, 0, 90)

        self._history.append(theta_deg)
        return theta_deg

    def perspective_correction_factor(self, theta_deg: float) -> float:
        """
        计算透视校正因子 (前缩短补偿)。

        当面内角度因前缩短被低估时应用：
            angle_corrected = angle_measured * factor

        公式: factor = 1 / cos(theta)，限幅 [1.0, 2.5]
        theta=45°→factor≈1.41, theta=60°→factor=2.0, theta>66°→已达上限2.5
        上限2.5对应theta≈66°, 超过此角度前缩短效应无法可靠校正
        """
        theta_rad = np.radians(theta_deg)
        factor = 1.0 / max(np.cos(theta_rad), 0.1)
        return float(np.clip(factor, 1.0, 2.5))

    def correct_front_angle(self, angle_measured: float, theta_deg: float) -> float:
        """对正面视角测量的角度施加透视校正。"""
        factor = self.perspective_correction_factor(theta_deg)
        corrected = angle_measured * factor
        # 限制最大2.5倍，且不超过180度
        return float(min(corrected, min(angle_measured * 2.5, 180.0)))

    def reset(self):
        self._history.clear()

    @property
    def median_angle(self) -> float:
        return float(np.median(self._history)) if self._history else 45.0


# ══════════════════════════════════════════════════════════════
#  ViewConfidenceScorer — 为每个视角的质量打分
# ══════════════════════════════════════════════════════════════
class ViewConfidenceScorer:
    """
    为正面/侧面视角的每帧关键点质量打分，用于融合加权。

    评分维度:
    - visibility_score: 关键点可见性与置信度
    - segment_length_score: 肢体段投影长度与预期比例
    - sagittal_score: 适合角度计算的视角质量
    """

    def score_front(self, keypoints: np.ndarray, camera_theta: float) -> dict:
        """
        评估正面视角质量。

        返回:
            visibility: [0,1]  关键点可见性
            sagittal:   [0,1]  矢状面适合度（侧面视角更好时，此值较低）
            composite:  [0,1]  综合得分
        """
        kp = keypoints
        vis = self._visibility(kp)
        sag = 1.0 - min(camera_theta / 90.0, 1.0)  # 接近正面时正面视角更有价值
        seg = self._segment_ratio_score(kp, is_front=True)
        composite = 0.4 * vis + 0.3 * sag + 0.3 * seg
        return {"visibility": vis, "sagittal": sag, "segment": seg, "composite": composite}

    def score_side(self, keypoints: np.ndarray, camera_theta: float) -> dict:
        """
        评估侧面视角质量。
        """
        kp = keypoints
        vis = self._visibility(kp)
        sag = min(camera_theta / 90.0, 1.0)  # 侧面视角时侧面视角更有价值
        seg = self._segment_ratio_score(kp, is_front=False)
        composite = 0.4 * vis + 0.4 * sag + 0.2 * seg
        return {"visibility": vis, "sagittal": sag, "segment": seg, "composite": composite}

    def _visibility(self, kp: np.ndarray) -> float:
        """计算患侧髋膝踝关键点的可见性得分。"""
        # 检查髋、膝、踝三个关键点
        valid_count = 0
        for idx in [COCO_HIP_LEFT, COCO_HIP_RIGHT, COCO_KNEE_LEFT, COCO_KNEE_RIGHT,
                     COCO_ANKLE_LEFT, COCO_ANKLE_RIGHT]:
            if _valid_kp(kp, idx):
                valid_count += 1
        return valid_count / 6.0

    def _segment_ratio_score(self, kp: np.ndarray, is_front: bool) -> float:
        """
        评估肢体段长度比例合理性。

        从正面看，左右大腿/小腿长度应大致相等（ratio ≈ 1）。
        从侧面看，同侧大腿/小腿比例应 ≈ 1.2（大腿稍长）。
        """
        score = 0.0; count = 0
        pairs = [(COCO_HIP_LEFT, COCO_KNEE_LEFT, COCO_HIP_RIGHT, COCO_KNEE_RIGHT),
                 (COCO_KNEE_LEFT, COCO_ANKLE_LEFT, COCO_KNEE_RIGHT, COCO_ANKLE_RIGHT)]
        for p1, p2, p3, p4 in pairs:
            if _valid_kp(kp, p1) and _valid_kp(kp, p2) and _valid_kp(kp, p3) and _valid_kp(kp, p4):
                len_left = _distance(kp[p1], kp[p2])
                len_right = _distance(kp[p3], kp[p4])
                if len_left > 0 and len_right > 0:
                    ratio = len_left / len_right
                    if is_front:
                        # 正面时左右应对称
                        score += max(0, 1.0 - abs(ratio - 1.0))
                    else:
                        # 侧面时应有合理比例
                        score += max(0, 1.0 - min(abs(ratio - 1.2), abs(ratio - 0.83)))
                    count += 1
        return score / max(count, 1)


# ══════════════════════════════════════════════════════════════
#  AngleFusionEngine — 核心角度融合引擎
# ══════════════════════════════════════════════════════════════
class AngleFusionEngine:
    """
    将正面和（可选的）侧面视角角度融合为单一高精度角度序列。

    工作模式:
    1. 双视图（正面+侧面）: 置信度加权融合
    2. 仅侧视图: 直接使用，时间平滑
    3. 仅前视图: 透视校正 + 时间平滑
    """

    def __init__(self, temporal_sigma: float = 2.0, height_cm: float = 170.0):
        """
        temporal_sigma: 时间平滑的高斯sigma（帧数）。越大越平滑。
        height_cm: 患者身高，用于透视估计。
        """
        self._perspective = PerspectiveEstimator()
        self._confidence = ViewConfidenceScorer()
        self._height_cm = height_cm
        self._smooth_alpha = 1.0 / max(temporal_sigma, 0.5)
        self._last_smooth: Optional[float] = None
        self._last_pred: Optional[float] = None
        self._frame_count = 0
        self._fused_angles: List[float] = []
        self._camera_thetas: List[float] = []
        self._fusion_weights_front: List[float] = []
        self._fusion_weights_side: List[float] = []
        self._mode = "unknown"  # "front_only", "side_only", "dual"

    def fuse_frame(self,
                   front_kp: Optional[np.ndarray],
                   side_kp: Optional[np.ndarray],
                   side_indices: Tuple[int, int, int],
                   front_angle_raw: float,
                   side_angle_raw: Optional[float]) -> float:
        """
        融合单帧的角度。

        参数:
            front_kp: 正面视角17/33关键点数组，或None
            side_kp: 侧面视角关键点数组，或None
            side_indices: (hip_idx, knee_idx, ankle_idx) 患侧索引
            front_angle_raw: 从正面计算的原始角度
            side_angle_raw: 从侧面计算的原始角度，或None

        返回:
            fused_angle: 融合后的膝关节屈曲角度
        """
        self._frame_count += 1
        has_front = front_kp is not None and front_angle_raw > 0
        has_side = side_kp is not None and side_angle_raw is not None and side_angle_raw > 0

        # ── 估计摄像头角度 ──
        theta = 45.0
        if has_front:
            theta = self._perspective.estimate_camera_angle(front_kp, self._height_cm)
        self._camera_thetas.append(theta)

        # ── 加权融合 ──
        if has_front and has_side:
            self._mode = "dual"
            front_score = self._confidence.score_front(front_kp, theta)
            side_score = self._confidence.score_side(side_kp, theta)
            w_front = front_score["composite"]
            w_side = side_score["composite"]

            # 校正正面角度（透视校正）
            front_corrected = self._perspective.correct_front_angle(front_angle_raw, theta)

            # 侧面角度已经是矢状面，无需校正
            fused = (w_front * front_corrected + w_side * side_angle_raw) / max(w_front + w_side, 1e-6)
            self._fusion_weights_front.append(w_front)
            self._fusion_weights_side.append(w_side)

        elif has_side:
            self._mode = "side_only"
            fused = side_angle_raw

        elif has_front:
            self._mode = "front_only"
            fused = self._perspective.correct_front_angle(front_angle_raw, theta)
        else:
            # 无有效数据：使用预测值或0
            if self._last_smooth is not None and self._last_pred is not None:
                fused = 2 * self._last_smooth - self._last_pred
            elif self._last_smooth is not None:
                fused = self._last_smooth
            else:
                fused = 0.0

        # ── 时间平滑（防止帧间跳变）──
        if self._last_smooth is None:
            smoothed = fused
        else:
            # 预测 = 线性外推
            if self._last_pred is not None:
                pred = 2 * self._last_smooth - self._last_pred
            else:
                pred = self._last_smooth
            # 指数平滑
            alpha = self._smooth_alpha
            smoothed = pred + alpha * (fused - pred)

        self._last_pred = self._last_smooth if self._last_smooth is not None else smoothed
        self._last_smooth = smoothed
        self._fused_angles.append(smoothed)

        return float(np.clip(smoothed, 0, 180))

    def get_stats(self) -> dict:
        """返回融合过程的统计信息。"""
        return {
            "mode": self._mode,
            "frame_count": self._frame_count,
            "median_camera_theta": float(np.median(self._camera_thetas)) if self._camera_thetas else 0,
            "fusion_weights_front_avg": float(np.mean(self._fusion_weights_front)) if self._fusion_weights_front else 0,
            "fusion_weights_side_avg": float(np.mean(self._fusion_weights_side)) if self._fusion_weights_side else 0,
        }

    @property
    def mode(self) -> str:
        return self._mode

    def reset(self):
        """重置所有状态（新视频分析前调用）。"""
        self._perspective.reset()
        self._last_smooth = None
        self._last_pred = None
        self._frame_count = 0
        self._fused_angles.clear()
        self._camera_thetas.clear()
        self._fusion_weights_front.clear()
        self._fusion_weights_side.clear()
        self._mode = "unknown"
