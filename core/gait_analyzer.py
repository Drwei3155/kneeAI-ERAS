"""
gait_analyzer.py — 步态分析与关键点可视化工具（无 PySide6 依赖）

从 video_thread.py 提取，消除服务器端对 Qt 的依赖。
包含:
  - GaitPhaseDetector: 基于踝关节Y坐标时序的步态分期检测
  - SmartSideDetector: 正面视频侧别可见性分析
  - draw_skeleton: COCO17/33 骨架绘制
"""
import cv2
import numpy as np
from scipy.signal import savgol_filter, find_peaks

from utils.constants import (
    LEFT_HIP, RIGHT_HIP, LEFT_KNEE, RIGHT_KNEE,
    LEFT_ANKLE, RIGHT_ANKLE,
    SKELETON, SKELETON_COLORS,
)
from utils.signal_utils import savgol_window


# ══════════════════════════════════════════════════════════════
#  COCO17/33 骨架绘制
# ══════════════════════════════════════════════════════════════
def draw_skeleton(frame, kp_main):
    """在帧上绘制骨干骨骼框架图（类科幻风格）。"""
    kp = np.array(kp_main, dtype=np.float32)
    # ── 骨骼层（暗辉光底线 + 亮主骨） ──
    for (i, j) in SKELETON:
        if i >= len(kp) or j >= len(kp):
            continue
        x1, y1 = int(kp[i][0]), int(kp[i][1])
        x2, y2 = int(kp[j][0]), int(kp[j][1])
        if x1 <= 0 or y1 <= 0 or x2 <= 0 or y2 <= 0:
            continue
        color = SKELETON_COLORS.get((i, j), (0, 255, 255))
        # 辉光底层（宽、暗）
        glow = tuple(c // 3 for c in color)
        cv2.line(frame, (x1, y1), (x2, y2), glow, 8, cv2.LINE_AA)
        # 骨骼主层
        cv2.line(frame, (x1, y1), (x2, y2), color, 3, cv2.LINE_AA)
    # ── 中轴线高亮（躯干） ──
    for (i, j) in SKELETON:
        if i >= len(kp) or j >= len(kp):
            continue
        x1, y1 = int(kp[i][0]), int(kp[i][1])
        x2, y2 = int(kp[j][0]), int(kp[j][1])
        if x1 <= 0 or y1 <= 0 or x2 <= 0 or y2 <= 0:
            continue
        # 躯干连接线用亮白色强调中线
        if (i, j) in ((5, 6), (5, 11), (6, 12), (11, 12)):
            cv2.line(frame, (x1, y1), (x2, y2), (255, 255, 255), 2, cv2.LINE_AA)
    # ── 关键点（暗辉光环 + 实心点 + 高光核心） ──
    for idx_pt, pt in enumerate(kp):
        x, y = int(pt[0]), int(pt[1])
        if x <= 0 or y <= 0:
            continue
        if idx_pt <= 4:
            dot_color = (0, 215, 255)
        elif idx_pt <= 10:
            dot_color = (0, 165, 255)
        else:
            dot_color = (255, 0, 128)
        # 辉光环（暗、宽）
        glow_c = tuple(c // 3 for c in dot_color)
        cv2.circle(frame, (x, y), 6, glow_c, -1, cv2.LINE_AA)
        # 实心点
        cv2.circle(frame, (x, y), 3, dot_color, -1, cv2.LINE_AA)
        # 白色高光核心
        cv2.circle(frame, (x, y), 1, (255, 255, 255), -1)


# ══════════════════════════════════════════════════════════════
#  步态分期检测器
# ══════════════════════════════════════════════════════════════
class GaitPhaseDetector:
    """基于踝关节 Y 坐标时序，自动识别步态分期。"""

    STANCE       = "stance"
    SWING        = "swing"
    HEEL_STRIKE  = "heel_strike"
    TOE_OFF      = "toe_off"

    def __init__(self, fps: float, body_height_cm: float = 170.0,
                 px_per_m: float = None):
        self.fps             = fps
        self.body_height_cm  = body_height_cm
        self._px_per_m       = px_per_m
        self._ankle_y: list  = []
        self._hip_x:   list  = []
        self._height_px: list = []
        self.frame_phases:    list = []
        self.heel_strikes:    list = []
        self.toe_offs:        list = []
        self.gait_cycles:     list = []

    def add_frame(self, ankle_y: float, hip_x: float = 0.0,
                  full_body_height_px: float = 0.0):
        self._ankle_y.append(float(ankle_y))
        self._hip_x.append(float(hip_x))
        self._height_px.append(float(full_body_height_px))

    def analyze(self) -> bool:
        n = len(self._ankle_y)
        min_len = int(self.fps * 1.5)
        if n < min_len:
            self.frame_phases = [self.SWING] * n
            return False

        ay = np.array(self._ankle_y)
        wl = savgol_window(self.fps)
        try:
            ay_s = savgol_filter(ay, window_length=wl, polyorder=3)
        except Exception:
            ay_s = ay.copy()

        dist = max(int(self.fps * 0.45), 5)
        prom = ay_s.std() * 0.25

        hs_idx, _ = find_peaks(ay_s, distance=dist, prominence=prom)
        to_idx, _ = find_peaks(-ay_s, distance=dist, prominence=prom)

        self.heel_strikes = hs_idx.tolist()
        self.toe_offs     = to_idx.tolist()

        phases = [self.SWING] * n
        for hs in self.heel_strikes:
            next_tos = [t for t in self.toe_offs if t > hs]
            end = next_tos[0] if next_tos else n
            for f in range(hs, min(end + 1, n)):
                phases[f] = self.STANCE
        for hs in self.heel_strikes:
            if hs < n:
                phases[hs] = self.HEEL_STRIKE
        for to in self.toe_offs:
            if to < n:
                phases[to] = self.TOE_OFF

        self.frame_phases = phases

        self.gait_cycles = []
        for i, hs1 in enumerate(self.heel_strikes[:-1]):
            hs2 = self.heel_strikes[i + 1]
            mid = (hs1 + hs2) // 2
            btwn = [t for t in self.toe_offs if hs1 < t < hs2]
            to_fr = btwn[0] if btwn else mid
            self.gait_cycles.append((int(hs1), int(to_fr), int(hs2)))

        return len(self.heel_strikes) >= 2

    def get_phase_angles(self, angles):
        """按步态阶段分组角度数据。"""
        if not self.frame_phases or len(self.frame_phases) != len(angles):
            return {}

        stance_angles = []
        swing_angles = []
        hs_angles = []
        to_angles = []

        for phase, angle in zip(self.frame_phases, angles):
            if phase == self.STANCE:
                stance_angles.append(angle)
            elif phase == self.SWING:
                swing_angles.append(angle)
            elif phase == self.HEEL_STRIKE:
                hs_angles.append(angle)
            elif phase == self.TOE_OFF:
                to_angles.append(angle)

        return {
            "stance_angles": stance_angles,
            "swing_angles": swing_angles,
            "mean_stance_angle": np.mean(stance_angles) if stance_angles else 0,
            "mean_swing_angle": np.mean(swing_angles) if swing_angles else 0,
            "hs_angle_at_touchdown": hs_angles[0] if hs_angles else 0,
            "to_angle_at_liftoff": to_angles[0] if to_angles else 0,
        }

    def get_gait_metrics(self) -> dict:
        n_cycles = len(self.gait_cycles)
        if n_cycles == 0:
            return self._empty_metrics()

        durs = [(hs2 - hs1) / self.fps for hs1, to, hs2 in self.gait_cycles]
        mean_dur = float(np.mean(durs))
        cadence  = 120.0 / mean_dur if mean_dur > 0 else 0.0

        stance_ratios = []
        for hs1, to, hs2 in self.gait_cycles:
            cyc = hs2 - hs1
            if cyc > 0:
                stance_ratios.append((to - hs1) / cyc)
        mean_stance = float(np.mean(stance_ratios)) if stance_ratios else 0.6

        gait_speed = 0.0
        step_len_m = 0.0

        hp = [h for h in self._height_px if h > 20]
        if self._px_per_m is not None and self._px_per_m > 0:
            px_per_m = self._px_per_m
        elif hp and self.body_height_cm > 0:
            mean_h_px = float(np.percentile(hp, 95))
            px_per_m  = mean_h_px / (self.body_height_cm / 100.0)
        else:
            px_per_m = None

        if px_per_m is not None and px_per_m > 0:
            hip_x = np.array(self._hip_x)
            step_pxs = []
            for hs1, to, hs2 in self.gait_cycles:
                if hs1 < len(hip_x) and hs2 < len(hip_x):
                    step_pxs.append(abs(float(hip_x[hs2]) - float(hip_x[hs1])))
            if step_pxs:
                step_len_m = float(np.mean(step_pxs)) / px_per_m
                gait_speed = step_len_m * cadence / 60.0

        if gait_speed > 5.0:
            gait_speed = 0.0

        if gait_speed == 0.0 and self.body_height_cm > 0:
            step_len_m = self.body_height_cm / 100.0 * 0.40
            gait_speed = step_len_m * cadence / 60.0

        if gait_speed == 0.0 and cadence > 0:
            step_len_m = 0.3
            gait_speed = step_len_m * cadence / 60.0

        return {
            "n_steps":                len(self.heel_strikes),
            "n_cycles":               n_cycles,
            "mean_cycle_duration_s":  round(mean_dur, 3),
            "cadence_steps_per_min":  round(cadence, 1),
            "mean_stance_pct":        round(mean_stance * 100, 1),
            "gait_speed_ms":          round(gait_speed, 3),
            "step_length_m":          round(step_len_m, 3),
            "heel_strike_frames":     self.heel_strikes,
            "toe_off_frames":         self.toe_offs,
            "frame_phases":           self.frame_phases,
            "gait_cycles":            self.gait_cycles,
            "pixel_height_valid":     len(hp) > 0,
            "pixel_height_median":    round(float(np.median(hp)), 1) if hp else 0,
        }

    @staticmethod
    def _empty_metrics():
        return {
            "n_steps": 0, "n_cycles": 0, "mean_cycle_duration_s": 0,
            "cadence_steps_per_min": 0, "mean_stance_pct": 0,
            "gait_speed_ms": 0, "step_length_m": 0,
            "heel_strike_frames": [], "toe_off_frames": [],
            "frame_phases": [], "gait_cycles": [],
            "pixel_height_valid": False, "pixel_height_median": 0,
        }

    @classmethod
    def from_keypoints(cls, angles: list, fps: float,
                       keypoints_sequence: list,
                       body_height_cm: float = 170.0,
                       px_per_m: float = None) -> "GaitPhaseDetector":
        """批处理模式：从预计算的关键点序列直接创建 GaitPhaseDetector。

        适用于服务器端/移动端上传关键点后直接分析，无需逐帧 add_frame。
        """
        detector = cls(fps=fps, body_height_cm=body_height_cm, px_per_m=px_per_m)
        for kp in keypoints_sequence:
            if kp is not None and len(kp) > 15:
                # 取可见侧踝关节 Y（患侧优先）
                l_ankle_y = kp[LEFT_ANKLE][1] if kp[LEFT_ANKLE][1] > 0 else None
                r_ankle_y = kp[RIGHT_ANKLE][1] if kp[RIGHT_ANKLE][1] > 0 else None
                ankle_y = l_ankle_y if l_ankle_y is not None else r_ankle_y
                if ankle_y is None:
                    ankle_y = 0.0

                # 髋关节 X 用于步长估算
                l_hip_x = kp[LEFT_HIP][0] if kp[LEFT_HIP][0] > 0 else None
                r_hip_x = kp[RIGHT_HIP][0] if kp[RIGHT_HIP][0] > 0 else None
                hip_x = l_hip_x if l_hip_x is not None else r_hip_x
                if hip_x is None:
                    hip_x = 0.0

                # 用可见侧膝-踝距离估算身高像素
                height_px = 0.0
                if l_ankle_y and kp[LEFT_KNEE][1] > 0:
                    height_px = abs(kp[LEFT_KNEE][1] - l_ankle_y) * 4.5
                elif r_ankle_y and kp[RIGHT_KNEE][1] > 0:
                    height_px = abs(kp[RIGHT_KNEE][1] - r_ankle_y) * 4.5

                detector.add_frame(ankle_y, hip_x, height_px)

        detector.analyze()
        return detector


# ══════════════════════════════════════════════════════════════
#  智能侧别检测
# ══════════════════════════════════════════════════════════════
class SmartSideDetector:
    """分析正面视频中哪侧肢体可见性更好。"""

    def __init__(self):
        self._left_lens:  list = []
        self._right_lens: list = []

    def add_frame(self, kp: np.ndarray):
        def seg_len(p1, p2):
            if p1[0] > 0 and p2[0] > 0:
                return float(np.linalg.norm(p1 - p2))
            return 0.0
        ll = seg_len(kp[LEFT_HIP], kp[LEFT_KNEE])
        rl = seg_len(kp[RIGHT_HIP], kp[RIGHT_KNEE])
        if ll > 5:
            self._left_lens.append(ll)
        if rl > 5:
            self._right_lens.append(rl)

    def suggest(self) -> dict:
        if not self._left_lens and not self._right_lens:
            return {"suggested_side": "左", "confidence": 0.0, "reason": "数据不足"}
        lm = float(np.median(self._left_lens)) if self._left_lens else 0.0
        rm = float(np.median(self._right_lens)) if self._right_lens else 0.0
        total = lm + rm
        if total < 1e-6:
            return {"suggested_side": "左", "confidence": 0.0, "reason": "无法判断"}
        l_ratio = lm / total
        r_ratio = rm / total
        if l_ratio > r_ratio + 0.05:
            side = "左"
            conf = round(l_ratio * 100, 1)
            reason = f"左侧髋膝段像素长度较大（{lm:.0f}px vs {rm:.0f}px），可见性更好"
        elif r_ratio > l_ratio + 0.05:
            side = "右"
            conf = round(r_ratio * 100, 1)
            reason = f"右侧髋膝段像素长度较大（{rm:.0f}px vs {lm:.0f}px），可见性更好"
        else:
            side = "左"
            conf = 50.0
            reason = f"双侧可见性相近（左{lm:.0f}px 右{rm:.0f}px），建议选侧面拍摄"
        return {"suggested_side": side, "confidence": conf, "reason": reason}
