"""
video_quality_checker.py
视频质量预检模块 — 在正式分析前快速评估视频可用性。

检查项目：
  1. 视频能否正常打开
  2. FPS 和帧率合理性
  3. 前 N 帧中人体关键点检测置信度
  4. 画面亮度与对比度
  5. 全身是否在画面内（髋/膝/踝均可见）
  6. 分辨率是否满足最低要求
"""
import cv2
import numpy as np
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Tuple

from core.fusion_engine import PerspectiveEstimator


@dataclass
class QualityReport:
    """质量检测报告"""
    passed:          bool  = False
    overall_score:   float = 0.0    # 0-100

    # 各项检测结果
    can_open:        bool  = False
    fps_ok:          bool  = False
    resolution_ok:   bool  = False
    brightness_ok:   bool  = False
    person_detected: bool  = False
    body_in_frame:   bool  = False
    avg_confidence:  float = 0.0    # 平均关键点置信度 0-1

    fps:       float = 0.0
    width:     int   = 0
    height:    int   = 0
    n_frames:  int   = 0

    warnings:  List[str] = field(default_factory=list)
    errors:    List[str] = field(default_factory=list)
    tips:      List[str] = field(default_factory=list)

    camera_theta_median: float = 45.0
    is_near_frontal: bool = False

    def summary(self) -> str:
        lines = [f"整体评分：{self.overall_score:.0f}/100  "
                 f"{'✅ 视频质量合格' if self.passed else '❌ 视频质量不足，请按提示调整'}"]
        if self.warnings:
            lines.append("\n⚠️ 警告：")
            lines.extend(f"  · {w}" for w in self.warnings)
        if self.errors:
            lines.append("\n❌ 错误：")
            lines.extend(f"  · {e}" for e in self.errors)
        if self.tips:
            lines.append("\n💡 拍摄建议：")
            lines.extend(f"  · {t}" for t in self.tips)
        return "\n".join(lines)


class VideoQualityChecker:
    """
    视频质量预检器。
    在启动完整分析线程前调用 check()，
    返回 QualityReport；如 report.passed == False，
    UI 应展示报告并提示用户重新拍摄。
    """

    # 阈值配置 (经验值, 基于标准视频采集实践)
    MIN_FPS             = 15.0    # <15fps姿态估计采样不足
    MIN_WIDTH           = 480     # SD最低分辨率
    MIN_HEIGHT          = 360
    MIN_BRIGHTNESS      = 40      # 过暗(<40)关键点检测失败率高
    MAX_BRIGHTNESS      = 215     # 过曝(>215)特征丢失
    MIN_CONTRAST        = 20      # 低对比度(<20)边缘模糊
    CONFIDENCE_THRESH   = 0.40    # MediaPipe单点置信度最小可接受值
    MIN_AVG_CONF        = 0.42    # 平均置信度下限(略高于单点阈值)
    SAMPLE_FRAMES       = 30      # 抽检帧数(等间隔, 约1秒@30fps)
    REQUIRED_KEYPOINTS  = [11, 12, 13, 14, 15, 16]  # 髋/膝/踝(COCO)

    def __init__(self, yolo_model=None, conf_threshold: float = 0.40):
        """
        yolo_model: 已加载的 YOLO 姿态模型，若为 None 则跳过关键点检查。
        """
        self.yolo_model     = yolo_model
        self.conf_threshold = conf_threshold

    def check(self, video_path: str) -> QualityReport:
        self._last_video_path = video_path
        r = QualityReport()

        # ── 1. 能否打开 ──
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            r.errors.append(f"无法打开视频文件：{video_path}")
            r.tips.append("请检查文件路径和格式（支持 .mp4 .avi .mov .mkv）")
            return r
        r.can_open = True

        # ── 2. 基本参数 ──
        r.fps      = cap.get(cv2.CAP_PROP_FPS) or 0.0
        r.width    = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        r.height   = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        r.n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if r.fps < self.MIN_FPS:
            r.warnings.append(f"帧率过低（{r.fps:.1f} fps，建议≥{self.MIN_FPS:.0f} fps）")
            r.tips.append("建议使用 30fps 或以上的摄像设置，帧率过低会降低角度估算精度")
        else:
            r.fps_ok = True

        if r.width < self.MIN_WIDTH or r.height < self.MIN_HEIGHT:
            r.warnings.append(
                f"分辨率偏低（{r.width}×{r.height}，建议≥{self.MIN_WIDTH}×{self.MIN_HEIGHT}）")
            r.tips.append("建议使用 720p（1280×720）及以上分辨率拍摄")
        else:
            r.resolution_ok = True

        # ── 3. 抽帧检测 ──
        step  = max(1, r.n_frames // self.SAMPLE_FRAMES)
        frames_checked = 0
        brightness_vals = []
        contrast_vals   = []
        conf_vals       = []
        body_in_frame_count = 0

        for fi in range(0, r.n_frames, step):
            if frames_checked >= self.SAMPLE_FRAMES:
                break
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
            ret, frame = cap.read()
            if not ret:
                continue

            # 亮度 / 对比度
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            brightness_vals.append(float(np.mean(gray)))
            contrast_vals.append(float(np.std(gray)))

            # 关键点检测
            if self.yolo_model is not None:
                try:
                    results = self.yolo_model(frame, verbose=False,
                                              conf=self.conf_threshold)
                    if results and len(results[0].keypoints.data) > 0:
                        kpts = results[0].keypoints.data[0].cpu().numpy()  # (17,3)
                        confs = kpts[:, 2]
                        conf_vals.append(float(np.mean(confs)))

                        # 检查下肢关键点是否在画面内且置信度合格
                        req_confs = [confs[ki] for ki in self.REQUIRED_KEYPOINTS if ki < len(kpts)]
                        if req_confs and np.mean(req_confs) >= self.CONFIDENCE_THRESH:
                            body_in_frame_count += 1
                except Exception:
                    pass

            frames_checked += 1

        cap.release()

        # ── 4. 亮度与对比度 ──
        if brightness_vals:
            avg_b = float(np.mean(brightness_vals))
            avg_c = float(np.mean(contrast_vals))
            if avg_b < self.MIN_BRIGHTNESS:
                r.warnings.append(f"画面过暗（均值亮度{avg_b:.0f}，建议>{self.MIN_BRIGHTNESS}）")
                r.tips.append("请在自然光或充足人工光照条件下拍摄，避免逆光")
            elif avg_b > self.MAX_BRIGHTNESS:
                r.warnings.append(f"画面过亮/曝光过度（亮度{avg_b:.0f}）")
                r.tips.append("避免在强直射阳光下拍摄，或降低摄像头曝光")
            else:
                r.brightness_ok = True

            if avg_c < self.MIN_CONTRAST:
                r.warnings.append(f"画面对比度不足（{avg_c:.0f}），服装与背景区分度低")
                r.tips.append("建议患者穿对比鲜明的衣物（深色衣物+浅色背景或反之）")

        # ── 5. 关键点检测结果 ──
        if conf_vals:
            r.avg_confidence  = float(np.mean(conf_vals))
            r.person_detected = True
            if r.avg_confidence < self.MIN_AVG_CONF:
                r.warnings.append(
                    f"平均关键点置信度偏低（{r.avg_confidence:.2f}，建议≥{self.MIN_AVG_CONF:.2f}）")
                r.tips.append("请确保患者全身在画面内，避免遮挡，保持侧面或正面对摄像头")

            body_ratio = body_in_frame_count / max(frames_checked, 1)
            if body_ratio >= 0.6:
                r.body_in_frame = True
            else:
                r.warnings.append(
                    f"下肢关键点有效帧率偏低（{body_ratio*100:.0f}%），部分帧无法检测髋/膝/踝")
                r.tips.append("摄像头建议放置于距患者 3-4 米处，高度约腰部，确保全身可见")
        elif self.yolo_model is None:
            r.tips.append("（未加载模型，跳过关键点置信度检查）")
            r.person_detected = True
            r.body_in_frame   = True
        else:
            r.errors.append("未在视频中检测到人体，请确认视频内容")
            r.tips.append("建议：画面中只有一名患者，保持全身可见，步行路径直线向前")

        # ── 6. 拍摄角度检测（正面 vs 侧面）──
        if conf_vals and frames_checked > 0:
            self._check_camera_angle(r, frames_checked, step)

        # ── 7. 通用拍摄建议 ──
        r.tips.append("标准拍摄：患者沿直线步行约6米，来回各一次，摄像头侧面90°放置")
        r.tips.append("固定摄像头（手持抖动会降低精度），保持患者在画面中心区域")

        # ── 8. 综合评分 ──
        score = 0.0
        score += 20.0 if r.fps_ok        else (10.0 if r.fps > 10 else 0.0)
        score += 15.0 if r.resolution_ok else (8.0 if r.width >= 320 else 0.0)
        score += 15.0 if r.brightness_ok else 5.0
        score += 20.0 if r.person_detected else 0.0
        score += 15.0 if r.body_in_frame   else (8.0 if r.person_detected else 0.0)
        if r.avg_confidence > 0:
            score += min(10.0, r.avg_confidence * 15.0) - 5.0
        # 拍摄角度扣分：接近正面时扣分
        if r.camera_theta_median < 30:
            score -= 15.0
        elif r.camera_theta_median < 45:
            score -= 5.0
        r.overall_score = round(max(0.0, min(100.0, score)), 1)
        r.passed        = (r.overall_score >= 55.0 and r.can_open
                           and not r.errors)

        return r

    def _check_camera_angle(self, r: QualityReport, frames_checked: int, step: int):
        """
        使用 PerspectiveEstimator 检测前N帧的 camera_theta。
        中位数 < 30°（接近正面）时，添加强制警告并建议重拍。
        """
        if not hasattr(self, '_perspective_estimator') or self._perspective_estimator is None:
            try:
                self._perspective_estimator = PerspectiveEstimator()
            except Exception:
                return

        if not hasattr(self, '_last_video_path'):
            return
        cap = cv2.VideoCapture(self._last_video_path)
        if not cap.isOpened():
            return

        theta_vals = []
        n_frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        sample_step = max(1, n_frames // self.SAMPLE_FRAMES)

        for fi in range(0, min(n_frames, sample_step * self.SAMPLE_FRAMES), sample_step):
            if len(theta_vals) >= self.SAMPLE_FRAMES:
                break
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
            ret, frame = cap.read()
            if not ret:
                continue
            if self.yolo_model is not None:
                try:
                    results = self.yolo_model(frame, verbose=False, conf=self.conf_threshold)
                    if results and len(results[0].keypoints.data) > 0:
                        kpts = results[0].keypoints.data[0].cpu().numpy()
                        theta = self._perspective_estimator.estimate_camera_angle(kpts)
                        theta_vals.append(theta)
                except Exception:
                    pass

        cap.release()

        if theta_vals:
            r.camera_theta_median = float(np.median(theta_vals))
            if r.camera_theta_median < 30:
                r.is_near_frontal = True
                r.warnings.append(
                    f"⚠️ 检测到拍摄角度接近正面（中位角度{r.camera_theta_median:.0f}°，"
                    f"远小于建议的45-90°侧面）")
                r.errors.append(
                    f"拍摄角度偏差过大（{r.camera_theta_median:.0f}°），"
                    f"正面2D角度误差可达±15°，力矩估算误差显著增大。"
                    f"\n    → 建议：侧面90°重新拍摄，摄像头与被摄者步行方向垂直。")
                r.tips.append(
                    "强制要求：摄像头应放置于患者侧面（矢状面），"
                    "与被摄者步行路径垂直，偏差不超过30°")


# ════════════════════════════════════════════════════════════════
#  实时拍摄引导 — 扩展 video_quality_checker 用于录制前检测
# ════════════════════════════════════════════════════════════════

class CheckStatus(Enum):
    """单项条件检测状态（用于 AR 叠加层颜色编码）"""
    PASS = "pass"         # ✅ 绿色 — 满足条件
    WARN = "warn"         # ⚠️ 黄色 — 可接受但建议改善
    FAIL = "fail"         # ❌ 红色 — 必须解决
    PENDING = "pending"   # ⭕ 灰色 — 等待检测


@dataclass
class ConditionResult:
    """单项环境条件检测结果"""
    status:  CheckStatus = CheckStatus.PENDING
    message: str = ""
    value:   Optional[float] = None


@dataclass
class FilmingConditions:
    """实时拍摄引导的综合检测结果"""
    distance:     ConditionResult = field(default_factory=ConditionResult)
    orientation:  ConditionResult = field(default_factory=ConditionResult)
    lighting:     ConditionResult = field(default_factory=ConditionResult)
    calibration:  ConditionResult = field(default_factory=ConditionResult)
    all_met:      bool = False
    can_record:   bool = False

    def update_all_met(self):
        """当所有条件为 PASS 时返回 True，允许开始录制。"""
        self.all_met = all(
            c.status == CheckStatus.PASS for c in
            [self.distance, self.orientation, self.lighting, self.calibration]
        )
        # 距离和朝向为硬性条件，光线和标定为建议
        self.can_record = (
            self.distance.status != CheckStatus.FAIL
            and self.orientation.status != CheckStatus.FAIL
        )


class FilmingGuide:
    """实时拍摄引导引擎 — 在录制前提供 AR 叠加层反馈。

    在启动录制前对摄像头画面进行逐帧检测，实时提示用户调整:
      - 患者与摄像头的距离（推荐 ~2m）
      - 患者朝向（侧面 90° ± 30°）
      - 光线是否充足
      - 标定物（A4 纸/绿色标记）是否在画面内

    使用方法:
        guide = FilmingGuide(yolo_model=model)
        for each frame from camera:
            conditions = guide.check_frame(frame, patient_height_m=1.70)
            overlay = guide.get_overlay_frame(frame, conditions)
            # 显示 overlay 给用户
            if conditions.all_met:
                # 允许开始录制
                break

    AR 叠加层文字颜色:
      - 绿色: 条件满足
      - 红色: 条件不满足（需调整）
      - 黄色: 建议改善
    """

    # 距离参数 (基于标准摄像头视角 FOV≈60°, 传感器 1/2.3")
    TARGET_DISTANCE_M = 2.0      # 最佳拍摄距离
    DISTANCE_TOL_M    = 0.5      # 允许偏差 ±0.5m
    MIN_DISTANCE_M    = 1.2      # 最近距离
    MAX_DISTANCE_M    = 4.0      # 最远距离

    # 朝向角度参数
    TARGET_ANGLE_DEG  = 90.0     # 侧面纯侧
    SIDE_ANGLE_MIN    = 50.0     # 可接受的侧面角下限
    FRONTAL_THRESHOLD = 30.0     # <30° 视为正面，严重偏差

    # 光线参数
    MIN_BRIGHTNESS    = 60       # 最低亮度（比后检更严格，因为实时要留余量）
    MAX_BRIGHTNESS    = 200
    MIN_CONTRAST      = 25

    # 稳定帧数要求: 连续 N 帧条件通过才算有效
    STABLE_FRAMES     = 5

    def __init__(self, yolo_model=None, conf_threshold: float = 0.40):
        self.yolo_model     = yolo_model
        self.conf_threshold = conf_threshold

        # 透视估计器
        self._perspective = None
        try:
            self._perspective = PerspectiveEstimator()
        except Exception:
            pass

        # 状态跟踪
        self._passed_frames  = 0   # 连续条件满足帧数
        self._conditions_history: List[FilmingConditions] = []

    # ── 核心接口 ──

    def check_frame(self, frame: np.ndarray,
                    patient_height_m: float = 1.70) -> FilmingConditions:
        """对单帧执行全部实时拍摄条件检测。

        Args:
            frame: 摄像头帧 (BGR)
            patient_height_m: 患者身高 (米), 用于距离估算

        Returns:
            FilmingConditions 包含所有检测结果
        """
        cond = FilmingConditions()

        # 1. 距离检测
        cond.distance = self._check_distance(frame, patient_height_m)

        # 2. 朝向检测
        cond.orientation = self._check_orientation(frame)

        # 3. 光线检测
        cond.lighting = self._check_lighting(frame)

        # 4. 标定物检测
        cond.calibration = self._check_calibration(frame)

        cond.update_all_met()

        # 连续帧计数
        if cond.all_met:
            self._passed_frames += 1
        else:
            self._passed_frames = 0

        self._conditions_history.append(cond)
        if len(self._conditions_history) > 30:
            self._conditions_history.pop(0)

        return cond

    def get_overlay_frame(self, frame: np.ndarray,
                          conditions: FilmingConditions) -> np.ndarray:
        """在帧上绘制 AR 叠加层（状态指示灯 + 文字引导）。"""
        overlay = frame.copy()

        h, w = frame.shape[:2]

        # ── 右上角条件状态灯 ──
        items = [
            ("DIST",   conditions.distance,    (0, 0)),
            ("ORIENT", conditions.orientation,  (0, 0)),
            ("LIGHT",  conditions.lighting,     (0, 0)),
            ("CALIB",  conditions.calibration,  (0, 0)),
        ]

        start_y = 40
        x = w - 180
        for i, (label, cr, _) in enumerate(items):
            color = self._status_color(cr.status)
            bg_color = self._status_bg_color(cr.status)
            y = start_y + i * 32

            # 背景
            cv2.rectangle(overlay, (x, y), (x + 170, y + 28), bg_color, -1)
            # 状态指示圆
            cv2.circle(overlay, (x + 14, y + 14), 6, color, -1)
            cv2.circle(overlay, (x + 14, y + 14), 6, (255,)*3, 1)
            # 文字
            cv2.putText(overlay, f"{label}: {cr.message}",
                       (x + 26, y + 20), cv2.FONT_HERSHEY_SIMPLEX,
                       0.4, color, 1)

        # ── 底部状态栏 ──
        if conditions.all_met:
            bar_color = (50, 200, 50)   # 绿底
            msg = "✅ 全部条件满足，可以开始录制"
        elif conditions.can_record:
            bar_color = (50, 150, 220)  # 蓝底 — 可录制但有建议项
            msg = "⚠️ 可录制但建议改善 (见右上角提示)"
        else:
            bar_color = (50, 50, 180)   # 红底
            msg = "❌ 条件不满足，请调整后录制 (见右上角提示)"

        cv2.rectangle(overlay, (0, h - 36), (w, h), bar_color, -1)
        cv2.putText(overlay, msg, (20, h - 12),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,)*3, 1)

        # ── 中间 AR 引导箭头/框（仅当朝向不对时） ──
        if conditions.orientation.status == CheckStatus.FAIL:
            self._draw_orientation_guide(overlay)

        # ── 距离参考框 ──
        if conditions.distance.status != CheckStatus.PASS:
            self._draw_distance_guide(overlay, conditions)

        return overlay

    def reset(self):
        """重置状态（新患者/新录制前调用）。"""
        self._passed_frames = 0
        self._conditions_history.clear()

    @property
    def is_stable(self) -> bool:
        """条件是否已稳定满足至少 STABLE_FRAMES 帧。"""
        return self._passed_frames >= self.STABLE_FRAMES

    # ── 内部检测方法 ──

    def _check_distance(self, frame: np.ndarray,
                        patient_height_m: float) -> ConditionResult:
        """利用人体检测框高度 / 面部大小估算距摄像头的距离。

        原理: 已知患者身高 + 检测框像素高度 → 近似距离
          distance_m ≈ (known_height_m * focal_length_px) / bbox_height_px

        若无检测模型，估算为 UNKNOWN。
        """
        cr = ConditionResult()
        if self.yolo_model is None:
            cr.status  = CheckStatus.PENDING
            cr.message = "未知（未加载模型）"
            return cr

        h_img, w_img = frame.shape[:2]

        try:
            results = self.yolo_model(frame, verbose=False,
                                      conf=self.conf_threshold)
            if not results or len(results[0].keypoints.data) == 0:
                cr.status  = CheckStatus.FAIL
                cr.message = "未检测到人体"
                return cr

            kpts = results[0].keypoints.data[0].cpu().numpy()  # (17,3)

            # 用鼻子到脚踝的像素高度估算
            nose   = kpts[0]   # COCO 0 = nose
            lankle = kpts[15]  # COCO 15 = left ankle
            rankle = kpts[16]  # COCO 16 = right ankle

            valid_kpts = [p for p in [nose, lankle, rankle] if p[2] > self.conf_threshold]
            if len(valid_kpts) < 2:
                # 没有足够的关键点，用检测框高度
                boxes = results[0].boxes.data.cpu().numpy()
                if len(boxes) > 0:
                    _, y1, _, y2, _, _ = boxes[0]
                    bbox_h = y2 - y1
                else:
                    cr.status  = CheckStatus.FAIL
                    cr.message = "无法估算距离"
                    return cr
            else:
                # 使用鼻子到脚踝的像素高度
                nose_pt  = nose[:2]
                # 取置信度更高的脚踝
                ankle_pt = lankle[:2] if lankle[2] > rankle[2] else rankle[:2]
                bbox_h   = float(np.linalg.norm(nose_pt - ankle_pt))

            if bbox_h < 20:
                cr.status  = CheckStatus.FAIL
                cr.message = f"人体过小 ({bbox_h:.0f}px)"
                return cr

            # 近似焦距 (假设传感器 1/2.3", FOV≈60°)
            focal_px = w_img * 0.8  # 粗略估计
            dist_m = (patient_height_m * focal_px) / bbox_h

            cr.value = dist_m

            if self.MIN_DISTANCE_M <= dist_m <= self.MAX_DISTANCE_M:
                if abs(dist_m - self.TARGET_DISTANCE_M) <= self.DISTANCE_TOL_M:
                    cr.status  = CheckStatus.PASS
                    cr.message = f"距离 {dist_m:.1f}m ✅"
                else:
                    cr.status  = CheckStatus.WARN
                    cr.message = f"距离 {dist_m:.1f}m (目标 2.0m)"
            else:
                cr.status  = CheckStatus.FAIL
                cr.message = f"距离 {dist_m:.1f}m (需 {self.MIN_DISTANCE_M}-{self.MAX_DISTANCE_M}m)"

        except Exception:
            cr.status  = CheckStatus.PENDING
            cr.message = "检测异常"

        return cr

    def _check_orientation(self, frame: np.ndarray) -> ConditionResult:
        """检测患者朝向（侧面/正面）。

        使用 PerspectiveEstimator 或简化版肩-髋角度判断。
        """
        cr = ConditionResult()
        if self.yolo_model is None:
            cr.status  = CheckStatus.PENDING
            cr.message = "未知（未加载模型）"
            return cr

        try:
            results = self.yolo_model(frame, verbose=False,
                                      conf=self.conf_threshold)
            if not results or len(results[0].keypoints.data) == 0:
                cr.status  = CheckStatus.FAIL
                cr.message = "未检测到人体"
                return cr

            kpts = results[0].keypoints.data[0].cpu().numpy()

            # 使用 PerspectiveEstimator 检测角度
            theta = None
            if self._perspective is not None:
                try:
                    theta = self._perspective.estimate_camera_angle(kpts)
                except Exception:
                    pass

            if theta is not None:
                cr.value = theta
                if theta >= self.SIDE_ANGLE_MIN:
                    cr.status  = CheckStatus.PASS
                    cr.message = f"侧面 {theta:.0f}° ✅"
                elif theta >= self.FRONTAL_THRESHOLD:
                    cr.status  = CheckStatus.WARN
                    cr.message = f"侧面 {theta:.0f}° (建议≥{self.SIDE_ANGLE_MIN:.0f}°)"
                else:
                    cr.status  = CheckStatus.FAIL
                    cr.message = f"正面 {theta:.0f}° 需侧面拍摄"
            else:
                # 后备: 肩宽 vs 髋宽判断
                ls = kpts[5]  # left shoulder
                rs = kpts[6]  # right shoulder
                lh = kpts[11]  # left hip
                rh = kpts[12]  # right hip

                if all(p[2] > self.conf_threshold for p in [ls, rs, lh, rh]):
                    shoulder_w = float(np.linalg.norm(ls[:2] - rs[:2]))
                    hip_w      = float(np.linalg.norm(lh[:2] - rh[:2]))
                    ratio = shoulder_w / max(hip_w, 1)

                    if ratio > 1.8:  # 正面视角
                        cr.status  = CheckStatus.FAIL
                        cr.message = "正面视角，需旋转90°"
                    elif ratio > 1.3:
                        cr.status  = CheckStatus.WARN
                        cr.message = "偏正面，建议更多侧面"
                    else:
                        cr.status  = CheckStatus.PASS
                        cr.message = "侧面通过 ✅"
                else:
                    cr.status  = CheckStatus.PENDING
                    cr.message = "关键点不足"

        except Exception:
            cr.status  = CheckStatus.PENDING
            cr.message = "检测异常"

        return cr

    def _check_lighting(self, frame: np.ndarray) -> ConditionResult:
        """检测光线是否充足。"""
        cr = ConditionResult()
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            brightness = float(np.mean(gray))
            contrast   = float(np.std(gray))
            cr.value = brightness

            if brightness < self.MIN_BRIGHTNESS:
                cr.status  = CheckStatus.FAIL
                cr.message = f"过暗 ({brightness:.0f})"
            elif brightness > self.MAX_BRIGHTNESS:
                cr.status  = CheckStatus.WARN
                cr.message = f"过亮 ({brightness:.0f})"
            elif contrast < self.MIN_CONTRAST:
                cr.status  = CheckStatus.WARN
                cr.message = f"对比度低 ({contrast:.0f})"
            else:
                cr.status  = CheckStatus.PASS
                cr.message = f"良好 ({brightness:.0f}) ✅"
        except Exception:
            cr.status  = CheckStatus.PENDING
            cr.message = "检测失败"

        return cr

    def _check_calibration(self, frame: np.ndarray) -> ConditionResult:
        """检查标定物（A4纸/绿色标记）是否在画面内。

        此处仅做有无检测，不做精确标定（精确标定在 calibration_marker.py）。
        """
        cr = ConditionResult()

        # 尝试 A4 纸检测
        a4_found = self._quick_a4_check(frame)
        if a4_found:
            cr.status  = CheckStatus.PASS
            cr.message = "A4参考纸 ✅"
            return cr

        # 尝试绿色圆形检测（简化版）
        green_found = self._quick_green_check(frame)
        if green_found:
            cr.status  = CheckStatus.PASS
            cr.message = "绿色标记 ✅"
            return cr

        cr.status  = CheckStatus.FAIL
        cr.message = "未检测到标定物"
        return cr

    # ── 辅助绘制方法 ──

    @staticmethod
    def _status_color(status: CheckStatus) -> Tuple[int, int, int]:
        return {
            CheckStatus.PASS:    (50,  200, 50),   # 绿
            CheckStatus.WARN:    (50,  200, 200),  # 黄
            CheckStatus.FAIL:    (50,  50,  200),  # 红
            CheckStatus.PENDING: (150, 150, 150),  # 灰
        }[status]

    @staticmethod
    def _status_bg_color(status: CheckStatus) -> Tuple[int, int, int]:
        return {
            CheckStatus.PASS:    (30,  60,  30),
            CheckStatus.WARN:    (40,  70,  50),
            CheckStatus.FAIL:    (50,  30,  30),
            CheckStatus.PENDING: (40,  40,  40),
        }[status]

    def _draw_orientation_guide(self, frame: np.ndarray):
        """绘制朝向指示箭头。"""
        h, w = frame.shape[:2]
        cx, cy = w // 2, h // 2

        # 圆弧箭头示意旋转方向
        cv2.arrowedLine(frame,
                       (cx - 60, cy), (cx + 60, cy),
                       (50, 200, 200), 2, tipLength=0.15)
        cv2.putText(frame, "→ 面对侧面方向 ←",
                   (cx - 100, cy - 20), cv2.FONT_HERSHEY_SIMPLEX,
                   0.5, (50, 200, 200), 1)

    def _draw_distance_guide(self, frame: np.ndarray,
                              conditions: FilmingConditions):
        """绘制距离参考框（指示目标位置）。"""
        h, w = frame.shape[:2]
        if conditions.distance.status == CheckStatus.FAIL:
            msg = f"距离不合适 ({conditions.distance.value:.1f}m)"
            color = (50, 50, 200)
        else:
            msg = f"距离微调 ({conditions.distance.value:.1f}m)"
            color = (50, 200, 200)
        cv2.putText(frame, msg, (20, 80), cv2.FONT_HERSHEY_SIMPLEX,
                   0.5, color, 1)

        # 如果人体过小画个放大框，过大画缩小框
        direction = ""
        if conditions.distance.value is not None:
            if conditions.distance.value > self.MAX_DISTANCE_M:
                direction = "→ 靠近"
            elif conditions.distance.value < self.MIN_DISTANCE_M:
                direction = "→ 后退"
        if direction:
            cv2.putText(frame, direction, (20, 100),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

    # ── 快速标定物检测 ──

    @staticmethod
    def _quick_a4_check(frame: np.ndarray) -> bool:
        """快速检测画面中是否有 A4 纸大小的矩形。"""
        try:
            h_img, w_img = frame.shape[:2]
            gray   = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            edges  = cv2.Canny(gray, 50, 150)
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL,
                                            cv2.CHAIN_APPROX_SIMPLE)

            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area < 0.001 * h_img * w_img or area > 0.25 * h_img * w_img:
                    continue
                peri = cv2.arcLength(cnt, True)
                approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
                if len(approx) != 4:
                    continue
                if not cv2.isContourConvex(approx):
                    continue

                pts = approx.reshape(4, 2)
                dx1 = float(np.linalg.norm(pts[1] - pts[0]))
                dy1 = float(np.linalg.norm(pts[2] - pts[1]))
                short = min(dx1, dy1)
                long  = max(dx1, dy1)
                if short < 1:
                    continue
                ratio = long / short
                if 1.0 <= ratio <= 2.0:  # A4 ≈ 1.414, 宽松允许 1.0-2.0
                    return True
        except Exception:
            pass
        return False

    @staticmethod
    def _quick_green_check(frame: np.ndarray) -> bool:
        """快速检测画面中是否有绿色圆形区域。"""
        try:
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            mask = cv2.inRange(hsv, np.array([35, 60, 60]),
                               np.array([85, 255, 255]))
            circles = cv2.HoughCircles(mask, cv2.HOUGH_GRADIENT,
                                       dp=1.2, minDist=20,
                                       param1=80, param2=25,
                                       minRadius=5, maxRadius=60)
            return circles is not None and len(circles[0]) >= 2
        except Exception:
            return False