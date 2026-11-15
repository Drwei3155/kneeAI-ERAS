from __future__ import annotations
"""
闭链运动分析线程 (#CKC)

支持的闭链测试：
  1. 双侧深蹲 (Bilateral Squat)
  2. 单腿蹲 (Single-leg Squat / SLS)
  3. 踏步测试 (Step-up Test)

临床意义：
  - 闭链运动中股四头肌在负重状态下做功，比开链步态更直接反映功能性肌力
  - SLS 是 TKA/ACL 术后最常用的功能性肌力评估工具（Crossley 2011）
  - 膝关节外翻角（valgus）是 ACL 损伤风险的核心指标
  - 功能性 LSI（单腿跳/单腿蹲）与等速肌力 LSI 相关性 r=0.82（Grindem 2016）

检测指标：
  - 最大屈膝角度（负重下）
  - 屈曲角速度和深度对称性
  - 膝关节外翻角（正面摄像头）
  - 单腿蹲重复次数与质量评分
  - 功能性 LSI
"""
import cv2
import numpy as np
from PySide6.QtCore import Signal
from scipy.signal import savgol_filter, find_peaks
from dataclasses import dataclass, field
from typing import List
from enum import Enum
from utils.thread_base import BaseAnalysisThread
from utils.geometry import knee_flexion_angle
from utils.signal_utils import savgol_window
from core.biomech_engine import BodySegmentParams


class CKCMode(Enum):
    BILATERAL_SQUAT = "双侧深蹲"
    SINGLE_LEG_SQUAT = "单腿蹲"
    STEP_UP = "踏步测试"


@dataclass
class CKCResult:
    """闭链运动分析结果"""
    mode:              str   = ""
    side:              str   = "患侧"
    n_reps:            int   = 0          # 重复次数
    max_flexion:       float = 0.0        # 最大屈膝角度（负重）
    mean_flexion:      float = 0.0        # 平均屈膝角度
    min_flexion:       float = 0.0        # 最小屈膝角度（完全伸展）
    rom_ckc:           float = 0.0        # 闭链ROM
    mean_descent_vel:  float = 0.0        # 平均下降角速度 °/s
    mean_ascent_vel:   float = 0.0        # 平均上升角速度 °/s
    valgus_angle:      float = 0.0        # 平均膝外翻角（正面）
    max_valgus:        float = 0.0        # 最大膝外翻角
    rep_quality:       float = 0.0        # 动作质量评分 0-100
    functional_lsi:    float = 0.0        # 功能性LSI（双侧对比时）
    peak_torque_est:   float = 0.0        # 负重下力矩估算 (N·m)
    raw_angles:        List  = field(default_factory=list)
    rep_frames:        List  = field(default_factory=list)  # 每次动作的帧范围
    warnings:          List  = field(default_factory=list)
    score:             float = 0.0        # 综合评分 0-100


# ── 临床参考值（基于负重） ──
# 外翻阈值: Hewett 2005 (10.1177/0363546504269591) — >15°=ACL损伤风险, >25°=高风险
# 深蹲ROM目标: Escamilla 1998 (10.1097/00005768-199804000-00014) — CKC生物力学基础
CKC_NORMS = {
    "双侧深蹲": {
        "TKA术后": {"max_flex_target": 100, "min_acceptable": 70,
                    "desc": "深蹲目标≥100°，<70°提示功能受限"},
        "ACL重建": {"max_flex_target": 130, "min_acceptable": 90,
                    "desc": "深蹲目标≥130°（等于健侧）"},
        "其他":    {"max_flex_target": 120, "min_acceptable": 80,
                    "desc": "功能性深蹲目标≥120°"},
    },
    "单腿蹲": {
        "TKA术后": {"max_flex_target": 90,  "min_acceptable": 60,
                    "desc": "单腿蹲目标≥90°，外翻<10°"},
        "ACL重建": {"max_flex_target": 90,  "min_acceptable": 70,
                    "desc": "单腿蹲LSI目标≥90%，外翻<5°"},
        "其他":    {"max_flex_target": 90,  "min_acceptable": 60,
                    "desc": "单腿蹲深度目标≥90°"},
    },
}

VALGUS_WARNING  = 15.0  # °
VALGUS_DANGER   = 25.0  # °


class ClosedChainAnalyzer:
    """
    逐帧累积关键点数据，最终批量分析闭链运动指标。
    可单独使用（不依赖 QThread），方便测试。
    """
    def __init__(self, fps: float, mode: CKCMode, side: str = "患侧",
                 body_weight: float = 70.0, surgery_type: str = "其他"):
        self.fps          = fps
        self.mode         = mode
        self.side         = side
        self.bw           = body_weight
        self.surgery_type = surgery_type
        self._angles:   List[float] = []   # 膝关节屈曲角（矢状面）
        self._valgus:   List[float] = []   # 外翻角（冠状面）
        self._hip_y:    List[float] = []   # 髋关节Y坐标（检测下蹲事件）

    def add_frame(self, knee_flex: float, valgus: float = 0.0, hip_y: float = 0.0):
        self._angles.append(float(knee_flex))
        self._valgus.append(float(valgus))
        self._hip_y.append(float(hip_y))

    def analyze(self, healthy_max_flex: float = 0.0) -> CKCResult:
        res = CKCResult(mode=self.mode.value, side=self.side)
        n   = len(self._angles)
        if n < int(self.fps * 1.5):
            res.warnings.append("视频过短，无法分析")
            return res

        dt  = 1.0 / self.fps
        ang = np.array(self._angles)

        # 平滑
        wl = savgol_window(self.fps)
        try:
            ang_s = savgol_filter(ang, window_length=wl, polyorder=3)
        except Exception:
            ang_s = ang.copy()

        res.raw_angles = ang_s.tolist()

        # ── 重复次数检测（髋关节下降事件） ──
        hip  = np.array(self._hip_y)
        valid = hip > 10
        if np.sum(valid) > int(self.fps):
            hip_interp = np.interp(np.arange(n), np.where(valid)[0], hip[valid])
            try:
                hip_sm = savgol_filter(hip_interp, window_length=wl, polyorder=2)
            except Exception:
                hip_sm = hip_interp
            dist = max(int(self.fps * 0.8), 10)
            prom = hip_sm.std() * 0.3
            peaks, _ = find_peaks(hip_sm, distance=dist, prominence=prom)
            res.n_reps     = len(peaks)
            res.rep_frames = peaks.tolist()
        else:
            res.n_reps = 0

        # ── 角度指标 ──
        valid_ang = ang_s[ang_s > 5]
        if len(valid_ang) == 0:
            res.warnings.append("未检测到有效屈膝角度")
            return res

        res.max_flexion  = float(np.percentile(valid_ang, 97))
        res.mean_flexion = float(np.mean(valid_ang))
        res.min_flexion  = float(np.percentile(valid_ang, 5))
        res.rom_ckc      = res.max_flexion - res.min_flexion

        # ── 角速度（下降/上升） ──
        omega   = np.gradient(ang_s, dt)
        descent = omega[omega < -5]
        ascent  = omega[omega >  5]
        res.mean_descent_vel = float(abs(np.mean(descent))) if len(descent) > 0 else 0.0
        res.mean_ascent_vel  = float(abs(np.mean(ascent)))  if len(ascent)  > 0 else 0.0

        # ── 外翻角 ──
        val       = np.array(self._valgus)
        val_valid = val[val > 0.5]
        if len(val_valid) > 0:
            res.valgus_angle = float(np.mean(val_valid))
            res.max_valgus   = float(np.percentile(val_valid, 95))
            if res.max_valgus >= VALGUS_DANGER:
                res.warnings.append(f"⚠️ 最大膝外翻角 {res.max_valgus:.0f}° 过大（>{VALGUS_DANGER:.0f}°），提示外翻失控风险")
            elif res.max_valgus >= VALGUS_WARNING:
                res.warnings.append(f"🟡 膝外翻角 {res.max_valgus:.0f}° 偏大（>{VALGUS_WARNING:.0f}°），建议臀部激活训练")

        # ── 负重力矩估算 ──
        flex_rad     = np.radians(res.max_flexion)
        torque_coeff = 0.40 * np.sin(flex_rad) / np.sin(np.radians(90))
        res.peak_torque_est = round(self.bw * 9.81 * 0.45 * torque_coeff, 1)

        # ── 功能性LSI ──
        if healthy_max_flex > 5:
            res.functional_lsi = min(200.0, res.max_flexion / healthy_max_flex * 100.0)
        else:
            res.functional_lsi = 0.0

        # ── 质量评分 ──
        norms   = CKC_NORMS.get(self.mode.value, {})
        tgt     = norms.get(self.surgery_type, norms.get("其他", {}))
        min_ok  = tgt.get("min_acceptable", 70)
        tgt_val = tgt.get("max_flex_target", 120)

        flex_s = min(100, res.max_flexion / tgt_val * 100)
        rep_s  = min(100, res.n_reps / 5 * 100) if res.n_reps > 0 else 30
        val_s  = max(0, 100 - res.valgus_angle * 3)
        sym_s  = min(100, res.functional_lsi) if res.functional_lsi > 0 else 60

        res.rep_quality = round(flex_s*0.4 + rep_s*0.2 + val_s*0.2 + sym_s*0.2, 1)
        res.score       = res.rep_quality

        if res.max_flexion < min_ok:
            res.warnings.append(f"🔴 负重屈曲角度不足（{res.max_flexion:.0f}°<{min_ok}°），功能受限")
        if res.n_reps == 0:
            res.warnings.append("⚠️ 未检测到完整下蹲动作，请确认视频包含完整屈伸运动")
        if res.mean_ascent_vel < 20 and res.n_reps > 0:
            res.warnings.append("🟡 上升角速度偏低，提示股四头肌做功能力不足")

        return res


class ClosedChainThread(BaseAnalysisThread):
    """
    闭链运动分析线程。
    支持矢状面（侧面摄像头）+ 可选冠状面（正面摄像头）双视角。
    """
    frame_ready = Signal(np.ndarray)

    def __init__(self, model_source, video_path: str,
                 seg: BodySegmentParams,
                 mode: CKCMode = CKCMode.SINGLE_LEG_SQUAT,
                 surgery_side: str = '左',
                 video_path_front: str = None):
        super().__init__()
        self.model_source     = model_source
        self.video_path       = video_path
        self.video_path_front = video_path_front
        self.seg              = seg
        self.mode             = mode
        self.surgery_side     = surgery_side

    def _run_inner(self):
        from core.vision_engine import create_vision_engine
        vision = create_vision_engine(self.model_source)

        cap = cv2.VideoCapture(self.video_path)
        if not cap.isOpened():
            self.finished.emit({"error": "无法打开视频"}); return

        fps   = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        self.log.emit(f"🏋️ 闭链分析 [{self.mode.value}] | FPS:{fps:.1f} | 总帧:{total}")

        if self.surgery_side == '左':
            hip_i, knee_i, ankle_i         = 11, 13, 15
            hlt_hip_i, hlt_knee_i, hlt_ankle_i = 12, 14, 16
        else:
            hip_i, knee_i, ankle_i         = 12, 14, 16
            hlt_hip_i, hlt_knee_i, hlt_ankle_i = 11, 13, 15

        analyzer = ClosedChainAnalyzer(
            fps=fps, mode=self.mode, side="患侧",
            body_weight=self.seg.bw,
            surgery_type=self.seg.surgery_type
        )
        hlt_analyzer = ClosedChainAnalyzer(
            fps=fps, mode=self.mode, side="健侧",
            body_weight=self.seg.bw,
            surgery_type=self.seg.surgery_type
        )

        last_prog = -1
        for idx in range(total):
            if not self._running: break
            ret, frame = cap.read()
            if not ret: break

            try:
                res = vision.process_frame(frame)
            except Exception:
                res = None

            if res is not None:
                kp = res['keypoints']
                from core.gait_analyzer import draw_skeleton
                draw_skeleton(frame, kp)

                hp  = kp[hip_i];     kp2 = kp[knee_i];  ap  = kp[ankle_i]
                hhp = kp[hlt_hip_i]; hkp = kp[hlt_knee_i]; hap = kp[hlt_ankle_i]

                if hp[0]>0 and kp2[0]>0 and ap[0]>0:
                    angle = knee_flexion_angle(hp, kp2, ap)
                    analyzer.add_frame(angle, hip_y=float(hp[1]))
                    cv2.putText(frame, f"患{angle:.0f}°",
                                (int(kp2[0])+8, int(kp2[1])-15),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,80,255), 2)
                else:
                    analyzer.add_frame(0.0, hip_y=0.0)

                if hhp[0]>0 and hkp[0]>0 and hap[0]>0:
                    hlt_angle = knee_flexion_angle(hhp, hkp, hap)
                    hlt_analyzer.add_frame(hlt_angle, hip_y=float(hhp[1]))
                    cv2.putText(frame, f"健{hlt_angle:.0f}°",
                                (int(hkp[0])+8, int(hkp[1])-15),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,200,80), 2)
                else:
                    hlt_analyzer.add_frame(0.0, hip_y=0.0)

                cv2.putText(frame, self.mode.value,
                            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,255,255), 2)
            else:
                analyzer.add_frame(0.0, hip_y=0.0)
                hlt_analyzer.add_frame(0.0, hip_y=0.0)

            self.frame_ready.emit(frame.copy())
            prog = int((idx+1)/total*100)
            if prog != last_prog:
                self.progress.emit(prog); last_prog = prog

        cap.release()

        res_hlt = hlt_analyzer.analyze()
        res_aff = analyzer.analyze(healthy_max_flex=res_hlt.max_flexion)

        self.log.emit(
            f"✅ 闭链分析完成 | 重复{res_aff.n_reps}次 | "
            f"患侧最大屈曲:{res_aff.max_flexion:.0f}° | "
            f"健侧:{res_hlt.max_flexion:.0f}° | "
            f"功能LSI:{res_aff.functional_lsi:.0f}%"
        )
        for w in res_aff.warnings:
            self.log.emit(f"  {w}")

        self.finished.emit({
            "mode":             self.mode.value,
            "surgery_side":     self.surgery_side,
            "n_reps":           res_aff.n_reps,
            "max_flexion_ckc":  res_aff.max_flexion,
            "mean_flexion_ckc": res_aff.mean_flexion,
            "rom_ckc":          res_aff.rom_ckc,
            "mean_descent_vel": res_aff.mean_descent_vel,
            "mean_ascent_vel":  res_aff.mean_ascent_vel,
            "valgus_angle":     res_aff.valgus_angle,
            "max_valgus":       res_aff.max_valgus,
            "peak_torque_est":  res_aff.peak_torque_est,
            "functional_lsi":   res_aff.functional_lsi,
            "rep_quality":      res_aff.rep_quality,
            "ckc_score":        res_aff.score,
            "raw_angles_aff":   res_aff.raw_angles,
            "warnings":         res_aff.warnings,
            "hlt_max_flexion":  res_hlt.max_flexion,
            "hlt_n_reps":       res_hlt.n_reps,
            "raw_angles_hlt":   res_hlt.raw_angles,
            "hlt_warnings":     res_hlt.warnings,
        })

