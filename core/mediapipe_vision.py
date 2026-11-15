"""MediaPipe Pose 封装 — 与 VisionEngine 接口兼容的替代引擎。

桌面端默认使用 YOLO (vision_engine.py)，移动端可切换为此引擎。
MediaPipe 输出33个关键点（BlazePose），内部映射为17个COCO关键点以保证兼容。
v2.0: 扩展输出33关键点 + 足部关键点，支持 COP 估算和更精细的步态分析。
"""
import cv2
import numpy as np

# MediaPipe BlazePose 33 → COCO 17 关键点映射
MP_TO_COCO = {
    0:  0,   # nose → nose
    2:  1,   # left_eye → left_eye
    5:  2,   # right_eye → right_eye
    7:  3,   # left_ear → left_ear
    8:  4,   # right_ear → right_ear
    11: 5,   # left_shoulder → left_shoulder
    12: 6,   # right_shoulder → right_shoulder
    13: 7,   # left_elbow → left_elbow
    14: 8,   # right_elbow → right_elbow
    15: 9,   # left_wrist → left_wrist
    16: 10,  # right_wrist → right_wrist
    23: 11,  # left_hip → left_hip
    24: 12,  # right_hip → right_hip
    25: 13,  # left_knee → left_knee
    26: 14,  # right_knee → right_knee
    27: 15,  # left_ankle → left_ankle
    28: 16,  # right_ankle → right_ankle
}

COCO_TO_MP = {v: k for k, v in MP_TO_COCO.items()}

# 足部关键点索引（MediaPipe 33点系统）
LEFT_HEEL = 29
RIGHT_HEEL = 30
LEFT_FOOT_INDEX = 31
RIGHT_FOOT_INDEX = 32
LEFT_ANKLE_MP = 27
RIGHT_ANKLE_MP = 28


class MediaPipeKalmanFilter:
    """与 KalmanKpFilter 接口一致的卡尔曼平滑器，支持可变关键点数"""
    def __init__(self, n_keypoints=17):
        self.n = n_keypoints
        self.filters = []
        for _ in range(n_keypoints):
            kf = cv2.KalmanFilter(4, 2)
            kf.measurementMatrix = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], np.float32)
            kf.transitionMatrix = np.array([[1, 0, 1, 0], [0, 1, 0, 1],
                                            [0, 0, 1, 0], [0, 0, 0, 1]], np.float32)
            kf.processNoiseCov = np.eye(4, dtype=np.float32) * 1e-2
            kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * 1e-1
            kf.errorCovPost = np.eye(4, dtype=np.float32)
            self.filters.append(kf)
        self._initialized = [False] * n_keypoints

    def update(self, kp):
        result = np.zeros((self.n, 2), dtype=np.float32)
        for i in range(min(self.n, len(kp))):
            x, y = float(kp[i][0]), float(kp[i][1])
            kf = self.filters[i]
            if not self._initialized[i] and (x != 0 or y != 0):
                kf.statePre = np.array([[x], [y], [0], [0]], np.float32)
                kf.statePost = np.array([[x], [y], [0], [0]], np.float32)
                self._initialized[i] = True
            kf.predict()
            if x != 0 or y != 0:
                corrected = kf.correct(np.array([[x], [y]], np.float32))
            else:
                corrected = kf.statePre
            result[i] = [corrected[0, 0], corrected[1, 0]]
        return result


class MediaPipeVisionEngine:
    """与 VisionEngine 接口兼容的 MediaPipe Pose 封装 v2.0。

    增强功能：
    - 输出全部 33 个 MediaPipe 关键点（含足跟、足尖）
    - 自动映射为 17 COCO 关键点保持后向兼容
    - 提供足部关键点访问接口
    - 支持移动端部署（is_mobile_friendly = True）

    用法:
        engine = MediaPipeVisionEngine()
        result = engine.process_frame(frame)
        coco_kps = result["keypoints"]      # (17,2) COCO 格式
        mp33_kps = result["keypoints_33"]   # (33,2) MediaPipe 格式
        foot_kps = result["foot_keypoints"]  # 足部关键点 dict
        angle = result["angle"]
    """

    # COCO 右腿关键点索引（保持兼容）
    K_HIP = 12
    K_KNEE = 14
    K_ANKLE = 16

    def __init__(self, model_path=None, model_complexity=1):
        """
        参数:
            model_path: 未使用（MediaPipe使用内置模型），保留以兼容接口
            model_complexity: 0=lite(移动端推荐), 1=full, 2=heavy
        """
        self.conf_threshold = 0.5
        self.model_complexity = model_complexity
        self.kalman = MediaPipeKalmanFilter(n_keypoints=17)
        self.kalman_33 = MediaPipeKalmanFilter(n_keypoints=33)
        self._last_valid_kp = None
        self._last_valid_33 = None
        self._pose = None
        self._init_pose()

    def _init_pose(self):
        """延迟初始化 MediaPipe Pose"""
        try:
            import mediapipe as mp
            self._mp_pose = mp.solutions.pose
            self._pose = self._mp_pose.Pose(
                static_image_mode=False,
                model_complexity=self.model_complexity,
                smooth_landmarks=True,
                enable_segmentation=False,
                min_detection_confidence=self.conf_threshold,
                min_tracking_confidence=0.5,
            )
        except ImportError:
            raise ImportError(
                "mediapipe 未安装。运行: pip install mediapipe"
            )
        except TypeError as e:
            if "subscriptable" in str(e):
                raise ImportError(
                    f"MediaPipe 需要 Python 3.9+（当前 Python 3.8）。"
                    f"请升级 Python 或安装旧版 mediapipe: pip install mediapipe==0.10.9"
                )
            raise

    def _mp_landmarks_to_coco(self, landmarks, h, w):
        """将 MediaPipe 33 关键点映射为 COCO 17 格式 (像素坐标)。"""
        coco_kp = np.zeros((17, 2), dtype=np.float32)
        for mp_idx, coco_idx in MP_TO_COCO.items():
            if mp_idx < len(landmarks):
                lm = landmarks[mp_idx]
                if lm.visibility > self.conf_threshold or lm.visibility > 0.5:
                    coco_kp[coco_idx] = [lm.x * w, lm.y * h]
        return coco_kp

    def _mp_landmarks_full(self, landmarks, h, w):
        """提取全部 33 个 MediaPipe 关键点 (像素坐标)。"""
        kp33 = np.zeros((33, 2), dtype=np.float32)
        for i, lm in enumerate(landmarks):
            if lm.visibility > 0.3:
                kp33[i] = [lm.x * w, lm.y * h]
        return kp33

    def _extract_foot_keypoints(self, kp33):
        """从33关键点提取足部关键点字典。"""
        if kp33 is None:
            return None
        return {
            "left_heel":  kp33[LEFT_HEEL].copy(),
            "right_heel": kp33[RIGHT_HEEL].copy(),
            "left_toe":   kp33[LEFT_FOOT_INDEX].copy(),
            "right_toe":  kp33[RIGHT_FOOT_INDEX].copy(),
            "left_ankle":  kp33[LEFT_ANKLE_MP].copy(),
            "right_ankle": kp33[RIGHT_ANKLE_MP].copy(),
        }

    def process_frame(self, frame):
        """
        处理单帧，返回与 VisionEngine.process_frame 一致的字典（v2.0 扩展）。

        返回:
            dict 包含:
                angle, angle_valid, hip_coord, knee_coord, ankle_coord,
                keypoints (np.ndarray, 17x2) — COCO 格式，后向兼容
                keypoints_33 (np.ndarray, 33x2) — MediaPipe 完整关键点
                foot_keypoints (dict) — 足部关键点
                foot_valid (bool) — 足部关键点是否有效
        """
        if frame is None:
            return None

        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self._pose.process(rgb)

        if results.pose_landmarks:
            kpts_33_raw = self._mp_landmarks_full(
                results.pose_landmarks.landmark, h, w
            )
            kpts_xy = self._mp_landmarks_to_coco(
                results.pose_landmarks.landmark, h, w
            )
        else:
            if self._last_valid_kp is not None:
                kpts_xy = self._last_valid_kp.copy()
                kpts_33_raw = self._last_valid_33.copy() if self._last_valid_33 is not None else np.zeros((33, 2), dtype=np.float32)
            else:
                return None

        if np.all(kpts_xy == 0):
            if self._last_valid_kp is not None:
                kpts_xy = self._last_valid_kp.copy()
                kpts_33_raw = self._last_valid_33.copy() if self._last_valid_33 is not None else np.zeros((33, 2), dtype=np.float32)
            else:
                return None

        kpts_smoothed = self.kalman.update(kpts_xy)
        kpts_33_smoothed = self.kalman_33.update(kpts_33_raw)

        hip = kpts_smoothed[self.K_HIP]
        knee = kpts_smoothed[self.K_KNEE]
        ankle = kpts_smoothed[self.K_ANKLE]

        valid_angle = (hip[0] > 0 and knee[0] > 0 and ankle[0] > 0)
        angle = self.calculate_angle(hip, knee, ankle) if valid_angle else 0.0

        foot_kps = self._extract_foot_keypoints(kpts_33_smoothed)
        foot_valid = self._check_foot_validity(foot_kps) if foot_kps else False

        if np.any(kpts_smoothed != 0):
            self._last_valid_kp = kpts_smoothed.copy()
        if np.any(kpts_33_smoothed != 0):
            self._last_valid_33 = kpts_33_smoothed.copy()

        return {
            "angle": angle,
            "angle_valid": valid_angle,
            "hip_coord": (int(hip[0]), int(hip[1])),
            "knee_coord": (int(knee[0]), int(knee[1])),
            "ankle_coord": (int(ankle[0]), int(ankle[1])),
            "keypoints": kpts_smoothed,
            "keypoints_33": kpts_33_smoothed,
            "foot_keypoints": foot_kps,
            "foot_valid": foot_valid,
        }

    def _check_foot_validity(self, foot_kps):
        """检查足部关键点的有效性"""
        if foot_kps is None:
            return False
        required = ["left_heel", "left_toe", "left_ankle",
                     "right_heel", "right_toe", "right_ankle"]
        for key in required:
            kp = foot_kps.get(key)
            if kp is None or np.all(kp == 0):
                return False
        return True

    def calculate_angle(self, p1, p2, p3):
        v1 = np.array(p1) - np.array(p2)
        v2 = np.array(p3) - np.array(p2)
        cos_theta = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
        angle = np.degrees(np.arccos(np.clip(cos_theta, -1.0, 1.0)))
        return 180 - angle

    def reset(self):
        self.kalman = MediaPipeKalmanFilter(n_keypoints=17)
        self.kalman_33 = MediaPipeKalmanFilter(n_keypoints=33)
        self._last_valid_kp = None
        self._last_valid_33 = None
        self._pose = None
        self._init_pose()

    @property
    def is_mobile_friendly(self) -> bool:
        """标记此引擎适合移动端部署"""
        return True
