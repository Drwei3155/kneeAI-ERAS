import cv2
import numpy as np
from ultralytics import YOLO


class KalmanKpFilter:
    """使用OpenCV卡尔曼滤波平滑关键点 (CV模型, 过程噪声1e-2, 测量噪声1e-1)"""
    def __init__(self, n_keypoints=17):
        self.n = n_keypoints
        self.filters = []
        for _ in range(n_keypoints):
            kf = cv2.KalmanFilter(4, 2)
            # 状态: [x, y, vx, vy]; 匀速(CV)运动模型 — 标准人体运动先验
            kf.measurementMatrix = np.array([[1,0,0,0],[0,1,0,0]], np.float32)
            kf.transitionMatrix = np.array([[1,0,1,0],[0,1,0,1],[0,0,1,0],[0,0,0,1]], np.float32)
            kf.processNoiseCov = np.eye(4, dtype=np.float32) * 1e-2    # 匀速模型标准过程噪声
            kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * 1e-1  # MediaPipe姿态估计典型测量噪声
            kf.errorCovPost = np.eye(4, dtype=np.float32)
            self.filters.append(kf)
        self._initialized = [False] * n_keypoints

    def update(self, kp):
        """kp: shape (N,2) 返回 np.ndarray (N,2)，保证类型正确"""
        result = np.zeros((self.n, 2), dtype=np.float32)
        for i in range(min(self.n, len(kp))):
            x, y = float(kp[i][0]), float(kp[i][1])
            kf = self.filters[i]
            if not self._initialized[i] and (x != 0 or y != 0):
                kf.statePre = np.array([[x],[y],[0],[0]], np.float32)
                kf.statePost = np.array([[x],[y],[0],[0]], np.float32)
                self._initialized[i] = True
            kf.predict()
            if x != 0 or y != 0:
                meas = np.array([[x],[y]], np.float32)
                corrected = kf.correct(meas)
            else:
                corrected = kf.statePre
            result[i] = [corrected[0,0], corrected[1,0]]
        return result  # 保证返回 np.ndarray


class VisionEngine:
    """卡尔曼滤波+置信度过滤插值"""
    def __init__(self, model_path):
        self.model = YOLO(model_path)
        self.K_HIP, self.K_KNEE, self.K_ANKLE = 12, 14, 16
        self.conf_threshold = 0.45
        self.kalman = KalmanKpFilter(n_keypoints=17)
        self._last_valid_kp = None  # np.ndarray (17,2)

    def process_frame(self, frame):
        """
        返回包含角度和坐标的字典，或None。
        keypoints 保证是 np.ndarray shape(17,2)，可直接调用 .astype(int)
        """
        results = self.model(frame, verbose=False, conf=self.conf_threshold)
        if not results or len(results[0].keypoints.data) == 0:
            # 无检测结果，使用上一帧插值
            if self._last_valid_kp is not None:
                kpts_xy = self._last_valid_kp.copy()
            else:
                return None
        else:
            kpts = results[0].keypoints.data[0].cpu().numpy()  # (17,3) x,y,conf

            # 置信度过滤：低于阈值的点置为0
            for i in range(len(kpts)):
                if kpts[i][2] < self.conf_threshold:
                    kpts[i][0] = kpts[i][1] = 0

            kpts_xy = kpts[:, :2]  # (17,2)

            # 如果全部为0，尝试使用上一帧插值
            if np.all(kpts_xy == 0):
                if self._last_valid_kp is not None:
                    kpts_xy = self._last_valid_kp.copy()
                else:
                    return None

        # 卡尔曼平滑，返回 np.ndarray (17,2)
        kpts_smoothed = self.kalman.update(kpts_xy)  # 保证是 np.ndarray

        # 提取髋膝踝（用于角度计算）
        hip   = kpts_smoothed[self.K_HIP]
        knee  = kpts_smoothed[self.K_KNEE]
        ankle = kpts_smoothed[self.K_ANKLE]

        # ✅ 修复：不因髋膝踝为0就丢弃整帧，仅标记低置信度
        valid_angle = (hip[0] > 0 and knee[0] > 0 and ankle[0] > 0)
        angle = self.calculate_angle(hip, knee, ankle) if valid_angle else 0.0

        # 只要有效帧就更新last_valid
        if np.any(kpts_smoothed != 0):
            self._last_valid_kp = kpts_smoothed.copy()

        return {
            "angle": angle,
            "angle_valid": valid_angle,
            "hip_coord":   (int(hip[0]),   int(hip[1])),
            "knee_coord":  (int(knee[0]),  int(knee[1])),
            "ankle_coord": (int(ankle[0]), int(ankle[1])),
            "keypoints": kpts_smoothed,  # ✅ 保留为 np.ndarray，不转list！
        }

    def calculate_angle(self, p1, p2, p3):
        from utils.geometry import knee_flexion_angle
        return knee_flexion_angle(p1, p2, p3)

    def reset(self):
        self.kalman = KalmanKpFilter(n_keypoints=17)
        self._last_valid_kp = None


def create_vision_engine(config: dict = None) -> VisionEngine:
    """工厂函数：根据配置创建姿势估计引擎。

    config 支持两种格式:
        1. 字典: {"pose_engine": "yolo"|"mediapipe"|"vitpose", "yolo_pose_path": "..."}
        2. 路径字符串: 直接作为 yolo 模型路径（向后兼容）

    默认返回 MediaPipe VisionEngine（v7.1起移动端优先）。
    """
    if config is None:
        config = {}

    engine_type = "mediapipe"
    yolo_path = "models/yolo11n-pose.pt"

    if isinstance(config, str):
        yolo_path = config
        engine_type = "mediapipe"
    elif isinstance(config, dict):
        engine_type = config.get("pose_engine", "mediapipe")
        yolo_path = config.get("yolo_pose_path", yolo_path)

    if engine_type == "vitpose":
        try:
            from core.vitpose_engine import ViTPoseEngine
            vitpose_model = config.get("vitpose_model", "vitpose-b") if isinstance(config, dict) else "vitpose-b"
            vitpose_checkpoint = config.get("vitpose_checkpoint", "") if isinstance(config, dict) else ""
            device = config.get("vitpose_device", "cpu") if isinstance(config, dict) else "cpu"
            engine = ViTPoseEngine(model_size=vitpose_model, device=device)
            if vitpose_checkpoint:
                engine.load_model(vitpose_checkpoint)
            return engine
        except ImportError:
            print("ViTPose 不可用，回退到 MediaPipe")
            pass

    if engine_type == "mediapipe":
        try:
            from core.mediapipe_vision import MediaPipeVisionEngine
            model_complexity = config.get("mediapipe_complexity", 1) if isinstance(config, dict) else 1
            return MediaPipeVisionEngine(model_complexity=model_complexity)
        except (ImportError, TypeError, Exception) as e:
            print(f"MediaPipe 不可用 ({e})，回退到 YOLO")
            pass

    return VisionEngine(yolo_path)
