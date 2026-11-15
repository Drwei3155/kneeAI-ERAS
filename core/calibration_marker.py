"""
calibration_marker.py — 标定物检测与像素-米换算

支持三种标定方式（优先级从高到低）:
  1. A4参考纸墙面标定  — 打印A4纸贴于墙面，零成本（推荐）          精度 ±1-2%
  2. 绿色圆形标定物     — 小腿外侧粘贴绿色圆形标记，间隔5cm       精度 ±1-2%
  3. 身高估算           — 基于身高估算像素比例（后备）             精度 ±5-10%

标定方式 1+2 使用本模块检测；方式 3 在 COMTracker 中作为后备。

文献:
- Karlsson et al. 1997: 髋膝踝彩色标记跟踪 — 10.1016/S1386-5056(97)00043-9
- Yang et al. 2019: 单摄像头步态标定验证 — 10.1049/iet-smt.2018.5246
- Hatamzadeh et al. 2024: 骨架长度保持的标定改进 — 10.1016/j.measurement.2024.114857
"""
from __future__ import annotations
import cv2
import numpy as np
from typing import Optional, List, Tuple


class CalibrationMarkerDetector:
    """检测小腿上的绿色圆形标定物并计算像素-米转换比例。

    标定物规格:
    - 颜色: 绿色 (推荐荧光绿, HSV H≈55-75)
    - 形状: 圆形, 直径 ~15mm
    - 间距: 精确 5cm (50mm)
    - 粘贴位置: 小腿外侧面, 沿胫骨方向排列
    """

    # HSV 绿色阈值范围 (荧光绿标定物)
    GREEN_LOWER = np.array([35, 60, 60])
    GREEN_UPPER = np.array([85, 255, 255])

    # 标定物物理间距 (米)
    MARKER_SPACING_M = 0.05

    def __init__(self, marker_spacing_m: float = 0.05):
        """
        Args:
            marker_spacing_m: 标定物之间的已知物理间距 (默认5cm)
        """
        self.marker_spacing_m = marker_spacing_m
        self._px_per_m: Optional[float] = None
        self._calibrated: bool = False
        self._confidence: float = 0.0
        self._marker_positions: List[Tuple[float, float]] = []
        self._detection_history: List[float] = []
        self._max_history = 30

    def detect(self, frame: np.ndarray) -> List[Tuple[float, float]]:
        """检测单帧中的绿色标定物圆心。

        Args:
            frame: BGR图像 (numpy array)

        Returns:
            圆心列表 [(x, y), ...], 按 y 坐标从近端到远端排序
        """
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.GREEN_LOWER, self.GREEN_UPPER)

        # 形态学清理
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.erode(mask, kernel, iterations=1)
        mask = cv2.dilate(mask, kernel, iterations=2)

        circles = cv2.HoughCircles(
            mask, cv2.HOUGH_GRADIENT,
            dp=1.2, minDist=20,
            param1=80, param2=25,
            minRadius=5, maxRadius=60
        )

        if circles is None or len(circles[0]) < 2:
            return []

        centers = [(float(c[0]), float(c[1])) for c in circles[0, :]]
        # 按 y 坐标从近端(上方)到远端(下方)排序
        centers.sort(key=lambda p: p[1])
        return centers

    def calibrate_from_frame(self, frame: np.ndarray) -> bool:
        """从单帧检测标定物并计算像素-米比例。

        Returns:
            True 如果标定成功 (至少检测到2个标定物且间距合理)
        """
        centers = self.detect(frame)
        if len(centers) < 2:
            return False

        # 计算相邻标定物之间的像素间距
        spacings_px = []
        for i in range(len(centers) - 1):
            dy = centers[i + 1][1] - centers[i][1]
            dx = centers[i + 1][0] - centers[i][0]
            dist = np.sqrt(dx ** 2 + dy ** 2)
            spacings_px.append(dist)

        # 用中位数间距 (抗异常值干扰)
        median_spacing_px = float(np.median(spacings_px))
        if median_spacing_px < 10:
            return False  # 间距太小, 检测失败或标定物太近

        px_per_m = median_spacing_px / self.marker_spacing_m

        # 间距一致性检查: 变异系数(CV)不应超过30%
        if len(spacings_px) >= 2:
            cv_val = float(np.std(spacings_px) / median_spacing_px) if median_spacing_px > 0 else 1.0
            if cv_val > 0.4:
                return False  # 标定物间距不一致, 可能误检

        self._px_per_m = px_per_m
        self._calibrated = True
        self._confidence = 1.0 - min(cv_val, 1.0) if len(spacings_px) >= 2 else 0.8
        self._marker_positions = centers
        self._detection_history.append(px_per_m)
        if len(self._detection_history) > self._max_history:
            self._detection_history.pop(0)

        return True

    def calibrate_multi_frame(self, frames: List[np.ndarray],
                               max_frames: int = 30) -> bool:
        """从多帧中寻找最佳标定帧, 取中位数 px_per_m。

        采样前 N 帧, 找到标定物检测稳定且间距 CV 最小的帧。

        Args:
            frames: 连续帧列表
            max_frames: 最多分析帧数

        Returns:
            True 如果找到有效标定数据
        """
        best_px_per_m = None
        best_cv = 1.0
        valid_count = 0
        all_px_per_m = []

        for frame in frames[:max_frames]:
            centers = self.detect(frame)
            if len(centers) < 2:
                continue

            spacings_px = []
            for i in range(len(centers) - 1):
                dy = centers[i + 1][1] - centers[i][1]
                dx = centers[i + 1][0] - centers[i][0]
                dist = np.sqrt(dx ** 2 + dy ** 2)
                spacings_px.append(dist)

            median_spacing = float(np.median(spacings_px))
            if median_spacing < 10:
                continue

            cv_val = float(np.std(spacings_px) / median_spacing) if len(spacings_px) >= 2 else 1.0
            if cv_val < 0.4:
                px_per_m = median_spacing / self.marker_spacing_m
                all_px_per_m.append(px_per_m)
                valid_count += 1
                if cv_val < best_cv:
                    best_cv = cv_val
                    best_px_per_m = px_per_m
                    self._marker_positions = centers

        if valid_count > 0:
            self._px_per_m = float(np.median(all_px_per_m))
            self._calibrated = True
            self._confidence = min(1.0, valid_count / 5.0)
            return True
        elif best_px_per_m is not None:
            self._px_per_m = best_px_per_m
            self._calibrated = True
            self._confidence = 0.5
            return True
        return False

    @property
    def px_per_m(self) -> Optional[float]:
        """当前标定的像素/米比例。"""
        return self._px_per_m

    @property
    def is_calibrated(self) -> bool:
        return self._calibrated and self._px_per_m is not None

    @property
    def confidence(self) -> float:
        """标定置信度 [0, 1]."""
        return self._confidence

    @property
    def mm_per_pixel(self) -> Optional[float]:
        """每像素对应的毫米数 (用于段长测量)。"""
        if self._px_per_m and self._px_per_m > 0:
            return 1000.0 / self._px_per_m
        return None

    @property
    def stable_px_per_m(self) -> Optional[float]:
        """历史中位数的稳定像素/米比例。"""
        if self._detection_history:
            return float(np.median(self._detection_history))
        return self._px_per_m

    def pixel_to_meter(self, pixel_distance: float) -> float:
        """将像素距离转换为米。"""
        if self._px_per_m and self._px_per_m > 0:
            return pixel_distance / self._px_per_m
        return 0.0

    def pixel_to_cm(self, pixel_distance: float) -> float:
        """将像素距离转换为厘米。"""
        return self.pixel_to_meter(pixel_distance) * 100.0

    def draw_markers(self, frame: np.ndarray,
                      color: Tuple[int, int, int] = (0, 255, 255)) -> np.ndarray:
        """在图像上绘制检测到的标定物位置, 用于可视化验证。"""
        out = frame.copy()
        for i, (cx, cy) in enumerate(self._marker_positions):
            cx_i, cy_i = int(cx), int(cy)
            cv2.circle(out, (cx_i, cy_i), 8, color, 2)
            cv2.circle(out, (cx_i, cy_i), 2, color, -1)
            if i > 0:
                px_prev, py_prev = int(self._marker_positions[i-1][0]), int(self._marker_positions[i-1][1])
                cv2.line(out, (px_prev, py_prev), (cx_i, cy_i), color, 1)
                # 标注间距
                mid_x = (px_prev + cx_i) // 2
                mid_y = (py_prev + cy_i) // 2
                dist_cm = self.pixel_to_cm(
                    np.sqrt((cx - px_prev)**2 + (cy - py_prev)**2))
                cv2.putText(out, f"{dist_cm:.1f}cm", (mid_x, mid_y - 5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
        # 标定状态
        if self.is_calibrated:
            status = f"CALIBRATED: {self._px_per_m:.0f} px/m (conf={self._confidence:.2f})"
        else:
            status = "CALIBRATING..."
        cv2.putText(out, status, (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 255, 0) if self.is_calibrated else (0, 0, 255), 1)
        return out

    def reset(self):
        """重置标定状态 (新视频开始前调用)。"""
        self._px_per_m = None
        self._calibrated = False
        self._confidence = 0.0
        self._marker_positions.clear()
        self._detection_history.clear()


# ════════════════════════════════════════════════════════════════
#  A4 参考纸标定（零成本方案，推荐首选）
# ════════════════════════════════════════════════════════════════

class A4PaperCalibrator:
    """通过检测墙面 A4 参考纸实现像素-米标定。

    使用方法:
      1. 打印一张 A4 纸（210×297mm），贴在患者步行路径侧面的墙面上
      2. 摄像头拍摄范围包含 A4 纸 + 患者全身
      3. 系统自动检测 A4 纸轮廓 → 计算 px_per_m

    检测策略:
      - 先尝试 ArUco 标记检测（需要 opencv-contrib-python，更鲁棒）
      - 若不可用，回退到轮廓检测 + 长宽比/面积过滤

    A4 尺寸: 210 × 297 mm (ISO 216)
      短边=0.210m, 长边=0.297m, 对角线=0.364m
      使用短边作为基准（通常纸的宽度方向在画面中更稳定）
    """

    # A4 物理尺寸 (米)
    A4_WIDTH_M  = 0.210   # 短边
    A4_HEIGHT_M = 0.297   # 长边
    A4_DIAG_M   = 0.364   # 对角线

    # 轮廓检测参数
    CANNY_THRESH1 = 50
    CANNY_THRESH2 = 150
    APPROX_EPSILON = 0.02       # 多边形逼近精度 (× 周长)
    MIN_AREA_RATIO = 0.001      # 最小面积占比 (相对画面)
    MAX_AREA_RATIO = 0.30       # 最大面积占比 (避免误检整面墙)
    ASPECT_RATIO_TOLERANCE = 0.30  # A4 长宽比 = 297/210 ≈ 1.414

    def __init__(self):
        self._px_per_m: Optional[float] = None
        self._calibrated: bool = False
        self._confidence: float = 0.0
        self._corners: Optional[np.ndarray] = None  # 四角坐标
        self._detection_history: List[float] = []
        self._max_history = 30
        self._has_aruco = self._check_aruco_available()

    # ── 公开接口 ──

    def calibrate(self, frame: np.ndarray) -> bool:
        """从单帧检测 A4 纸并计算 px_per_m。

        Returns:
            True 如果标定成功
        """
        corners = self.detect_paper(frame)
        if corners is None:
            return False

        # 已知 A4 短边 = 0.210 m,
        # 取短边与长边的中位数像素长度作为稳健估计
        side_lengths_px = self._compute_side_lengths(corners)

        # 短边 (width) → px_per_m
        short_px = float(np.median([
            side_lengths_px[0],  # top
            side_lengths_px[2],  # bottom
        ]))
        if short_px < 20:  # 像素太少，分辨率不足以做标定
            return False

        px_per_m_from_short = short_px / self.A4_WIDTH_M

        # 长边 (height) → px_per_m (交叉验证)
        long_px = float(np.median([
            side_lengths_px[1],  # right
            side_lengths_px[3],  # left
        ]))
        px_per_m_from_long = long_px / self.A4_HEIGHT_M

        # 取均值作为最终值
        px_per_m = (px_per_m_from_short + px_per_m_from_long) / 2.0

        # 一致性检查: 长短边比例应接近 1.414
        actual_ratio = long_px / short_px if short_px > 0 else 0
        expected_ratio = self.A4_HEIGHT_M / self.A4_WIDTH_M
        ratio_error = abs(actual_ratio / expected_ratio - 1.0)

        if ratio_error > self.ASPECT_RATIO_TOLERANCE:
            return False  # 长宽比偏差过大，可能是误检

        # 变异系数作为置信度
        cv_val = abs(px_per_m_from_short - px_per_m_from_long) / (px_per_m * 2)
        confidence = max(0.5, 1.0 - cv_val)

        self._px_per_m = px_per_m
        self._corners = corners
        self._calibrated = True
        self._confidence = confidence
        self._detection_history.append(px_per_m)
        if len(self._detection_history) > self._max_history:
            self._detection_history.pop(0)

        return True

    def detect_paper(self, frame: np.ndarray, min_area_px: int = 5000
                     ) -> Optional[np.ndarray]:
        """在画面中检测 A4 纸轮廓。

        Args:
            frame: BGR 图像
            min_area_px: 最小轮廓面积（像素）

        Returns:
            四角坐标数组 shape=(4,2)，按 左上->右上->右下->左下 排列，
            如果未检测到则返回 None
        """
        # 优先 ArUco 检测（更鲁棒）
        if self._has_aruco:
            corners = self._detect_aruco(frame)
            if corners is not None:
                return corners

        # 回退到轮廓检测
        return self._detect_contour(frame, min_area_px)

    def multi_frame_calibrate(self, frames: List[np.ndarray],
                               max_frames: int = 30) -> bool:
        """多帧稳健标定：取中位数 px_per_m。"""
        all_px_per_m = []
        valid_count = 0

        for frame in frames[:max_frames]:
            corners = self.detect_paper(frame)
            if corners is None:
                continue

            sides = self._compute_side_lengths(corners)
            short_px = float(np.median([sides[0], sides[2]]))
            long_px  = float(np.median([sides[1], sides[3]]))
            if short_px < 20 or long_px < 20:
                continue

            px_s = short_px / self.A4_WIDTH_M
            px_l = long_px  / self.A4_HEIGHT_M

            # 长宽比检查
            ratio = long_px / short_px
            exp   = self.A4_HEIGHT_M / self.A4_WIDTH_M
            if abs(ratio / exp - 1.0) > self.ASPECT_RATIO_TOLERANCE:
                continue

            px_m = (px_s + px_l) / 2.0
            all_px_per_m.append(px_m)
            valid_count += 1

        if valid_count == 0:
            return False

        self._px_per_m = float(np.median(all_px_per_m))
        self._calibrated = True
        self._confidence = min(1.0, valid_count / 5.0)
        return True

    # ── 属性 ──

    @property
    def px_per_m(self) -> Optional[float]:
        return self._px_per_m

    @property
    def is_calibrated(self) -> bool:
        return self._calibrated and self._px_per_m is not None

    @property
    def confidence(self) -> float:
        return self._confidence

    @property
    def corners(self) -> Optional[np.ndarray]:
        """A4 纸四角坐标 (用于可视化绘制)。"""
        return self._corners

    def pixel_to_meter(self, pixel_distance: float) -> float:
        if self._px_per_m and self._px_per_m > 0:
            return pixel_distance / self._px_per_m
        return 0.0

    def pixel_to_cm(self, pixel_distance: float) -> float:
        return self.pixel_to_meter(pixel_distance) * 100.0

    def draw_paper(self, frame: np.ndarray,
                   color: Tuple[int, int, int] = (0, 255, 0)) -> np.ndarray:
        """在图像上绘制检测到的 A4 纸轮廓。"""
        out = frame.copy()
        if self._corners is not None:
            pts = self._corners.reshape((-1, 1, 2)).astype(np.int32)
            cv2.polylines(out, [pts], True, color, 2)
            for i, (x, y) in enumerate(self._corners):
                cv2.circle(out, (int(x), int(y)), 6, color, -1)
                cv2.putText(out, str(i), (int(x) + 8, int(y) - 4),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        if self.is_calibrated:
            status = f"A4 CALIBRATED: {self._px_per_m:.0f} px/m"
        else:
            status = "A4 CALIBRATING..."
        cv2.putText(out, status, (10, 50), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 255, 0) if self.is_calibrated else (0, 0, 255), 1)
        return out

    def reset(self):
        self._px_per_m = None
        self._calibrated = False
        self._confidence = 0.0
        self._corners = None
        self._detection_history.clear()

    # ── 内部方法 ──

    def _check_aruco_available(self) -> bool:
        """检测 opencv-contrib-python 是否可用 (aruco 模块)。"""
        try:
            cv2.aruco
            return True
        except AttributeError:
            return False

    def _detect_aruco(self, frame: np.ndarray) -> Optional[np.ndarray]:
        """使用 ArUco 标记检测 A4 纸位置。

        打印 A4 纸时在四个角附近放置 ArUco 标记，
        检测到 ≥3 个标记后通过透视恢复纸面位置。
        """
        try:
            # A4 纸上印刷 4 个 ArUco 标记 (词典 DICT_4X4_50)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            dict_aruco = cv2.aruco.getPredefinedDictionary(
                cv2.aruco.DICT_4X4_50)
            params = cv2.aruco.DetectorParameters()
            detector = cv2.aruco.ArucoDetector(dict_aruco, params)
            corners_list, ids, _ = detector.detectMarkers(gray)

            if ids is None or len(ids) < 3:
                return None

            # 取所有检测到的角点的凸包作为纸面范围
            all_corners = np.vstack([c.reshape(4, 2) for c in corners_list])
            hull = cv2.convexHull(all_corners.astype(np.float32))
            # 近似为四边形
            epsilon = 0.02 * cv2.arcLength(hull, True)
            approx = cv2.approxPolyDP(hull, epsilon, True)
            if len(approx) != 4:
                return self._order_corners(all_corners)
            return self._order_corners(approx.reshape(4, 2).astype(np.float32))

        except Exception:
            return None

    def _detect_contour(self, frame: np.ndarray, min_area_px: int
                        ) -> Optional[np.ndarray]:
        """使用轮廓检测寻找 A4 纸四边形。"""
        h, w = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, self.CANNY_THRESH1, self.CANNY_THRESH2)

        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL,
                                        cv2.CHAIN_APPROX_SIMPLE)

        candidates = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < max(min_area_px, self.MIN_AREA_RATIO * h * w):
                continue
            if area > self.MAX_AREA_RATIO * h * w:
                continue

            perimeter = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, self.APPROX_EPSILON * perimeter, True)

            if len(approx) != 4:
                continue

            # 检查是否是凸四边形
            if not cv2.isContourConvex(approx):
                continue

            # 计算长宽比
            pts = approx.reshape(4, 2).astype(np.float32)
            sides = self._compute_side_lengths(pts)
            short_px = float(np.median([sides[0], sides[2]]))
            long_px  = float(np.median([sides[1], sides[3]]))
            if short_px < 1 or long_px < 1:
                continue

            actual_ratio = long_px / short_px
            expected_ratio = self.A4_HEIGHT_M / self.A4_WIDTH_M  # ≈1.414

            ratio_ok = abs(actual_ratio / expected_ratio - 1.0) <= self.ASPECT_RATIO_TOLERANCE
            if not ratio_ok:
                continue

            candidates.append((area, pts))

        if not candidates:
            return None

        # 取面积最大的合格四边形
        candidates.sort(key=lambda x: -x[0])
        best = candidates[0][1]
        return self._order_corners(best)

    @staticmethod
    def _compute_side_lengths(corners: np.ndarray) -> Tuple[float, ...]:
        """计算四边形四条边像素长度。

        Returns:
            (top, right, bottom, left) 像素长度
        """
        pts = corners.reshape(4, 2)
        top    = float(np.linalg.norm(pts[1] - pts[0]))
        right  = float(np.linalg.norm(pts[2] - pts[1]))
        bottom = float(np.linalg.norm(pts[3] - pts[2]))
        left   = float(np.linalg.norm(pts[0] - pts[3]))
        return top, right, bottom, left

    @staticmethod
    def _order_corners(pts: np.ndarray) -> np.ndarray:
        """将四个角点按 左上→右上→右下→左下 排序。"""
        pts = pts.reshape(4, 2).astype(np.float32)
        # 用中心点坐标排序
        cx = float(np.mean(pts[:, 0]))
        cy = float(np.mean(pts[:, 1]))
        # 左上: x<cx, y<cy → idx 0
        # 右上: x>cx, y<cy → idx 1
        # 右下: x>cx, y>cy → idx 2
        # 左下: x<cx, y>cy → idx 3
        ordered = np.zeros((4, 2), dtype=np.float32)
        tl = [p for p in pts if p[0] < cx and p[1] < cy]
        tr = [p for p in pts if p[0] > cx and p[1] < cy]
        br = [p for p in pts if p[0] > cx and p[1] > cy]
        bl = [p for p in pts if p[0] < cx and p[1] > cy]
        if tl: ordered[0] = tl[0]
        if tr: ordered[1] = tr[0]
        if br: ordered[2] = br[0]
        if bl: ordered[3] = bl[0]
        return ordered
