"""
bilateral_video_thread.py
双侧同步分析线程：支持正面+侧面双视频输入
- 正面视频：用于步态周期检测、步频、步速、对称性
- 侧面视频：用于膝关节屈曲角度精确计算、力矩分析
"""
import cv2
import numpy as np
from PySide6.QtCore import Signal
from scipy.signal import savgol_filter

from utils.constants import (
    LEFT_HIP, LEFT_KNEE, LEFT_ANKLE,
    RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE,
    NOSE, LEFT_EYE, RIGHT_EYE,
)
from utils.thread_base import BaseAnalysisThread
from utils.geometry import knee_flexion_angle
from core.vision_engine   import VisionEngine
from core.biomech_engine  import BiomechEngine, BodySegmentParams, estimate_muscle_strength, calculate_lsi
from core.clinical_conclusion  import generate_clinical_conclusion
from core.fusion_engine   import AngleFusionEngine
from core.gait_analyzer import (
    GaitPhaseDetector, SmartSideDetector, draw_skeleton,
)
from core.calibration_marker import CalibrationMarkerDetector


class BilateralVideoThread(BaseAnalysisThread):
    """
    支持双视频输入：
    - video_path_main:       主视频（侧面90°，用于角度计算 + 步态周期）
    - video_path_secondary:  副视频（正面，可选，用于步态周期增强）

    model_source: YOLO 模型路径字符串 或 配置字典。v7.1 默认自动选择 MediaPipe。
    """
    frame_ready           = Signal(np.ndarray)
    frame_secondary_ready = Signal(np.ndarray)

    def __init__(self, model_source, video_path_main: str, video_path_secondary: str = "",
                 seg: BodySegmentParams = None,
                 surgery_side: str = '左', position: str = '站立',
                 use_marker_calib: bool = False):
        super().__init__()
        self.model_source         = model_source
        self.video_path_main      = video_path_main
        self.video_path_secondary = video_path_secondary
        self.seg                  = seg
        self.surgery_side         = surgery_side
        self.position             = position
        self.dual_mode            = bool(video_path_secondary)
        self.use_marker_calib     = use_marker_calib
        self._marker_detector     = CalibrationMarkerDetector() if use_marker_calib else None
        self._marker_px_per_m     = None

        # 2D-3D 角度融合引擎
        body_h = seg.height_cm if seg and hasattr(seg, 'height_cm') else 170.0
        self.fusion_engine = AngleFusionEngine(temporal_sigma=2.0, height_cm=body_h)

        # 患侧/健侧索引
        if surgery_side == '左':
            self.aff_hip, self.aff_knee, self.aff_ankle = LEFT_HIP,  LEFT_KNEE,  LEFT_ANKLE
            self.hlt_hip, self.hlt_knee, self.hlt_ankle = RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE
        else:
            self.aff_hip, self.aff_knee, self.aff_ankle = RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE
            self.hlt_hip, self.hlt_knee, self.hlt_ankle = LEFT_HIP,  LEFT_KNEE,  LEFT_ANKLE

    def _detect_visible_side(self, vision, cap, num_frames=30):
        """快速扫描前 N 帧，判断哪侧肢体（左/右）正对摄像头。"""
        left_scores, right_scores = [], []
        for _ in range(num_frames):
            ret, frame = cap.read()
            if not ret:
                break
            res = vision.process_frame(frame)
            if res is None:
                continue
            kp = res['keypoints']
            # 左腿可见性：髋-膝 + 膝-踝像素距离之和
            if kp[LEFT_HIP][0] > 0 and kp[LEFT_KNEE][0] > 0 and kp[LEFT_ANKLE][0] > 0:
                left_scores.append(
                    float(np.linalg.norm(kp[LEFT_HIP] - kp[LEFT_KNEE])) +
                    float(np.linalg.norm(kp[LEFT_KNEE] - kp[LEFT_ANKLE]))
                )
            # 右腿
            if kp[RIGHT_HIP][0] > 0 and kp[RIGHT_KNEE][0] > 0 and kp[RIGHT_ANKLE][0] > 0:
                right_scores.append(
                    float(np.linalg.norm(kp[RIGHT_HIP] - kp[RIGHT_KNEE])) +
                    float(np.linalg.norm(kp[RIGHT_KNEE] - kp[RIGHT_ANKLE]))
                )
        # 回到视频开头
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        avg_left = float(np.mean(left_scores)) if left_scores else 0
        avg_right = float(np.mean(right_scores)) if right_scores else 0
        self.log.emit(f"   左侧可见度: {avg_left:.0f}px  右侧可见度: {avg_right:.0f}px")

        if avg_left > avg_right * 1.15:
            return "左"
        elif avg_right > avg_left * 1.15:
            return "右"
        return None  # 不明确

    def _run_inner(self):
        from core.vision_engine import create_vision_engine
        vision = create_vision_engine(self.model_source)
        # 副摄用独立引擎，防止卡尔曼滤波状态互相污染
        vision_side = create_vision_engine(self.model_source) if self.dual_mode else None
        engine_name = type(vision).__name__
        log_msg = (f"🔧 姿态引擎: {engine_name} "
                   f"{'(33关键点+足部)' if hasattr(vision, 'kalman_33') else '(17关键点)'}")
        print(log_msg)
        self.log.emit(log_msg)

        # 打开正面视频
        cap_main = cv2.VideoCapture(self.video_path_main)
        if not cap_main.isOpened():
            self.finished.emit({"error": "无法打开正面视频文件"})
            return

        # 打开侧面视频（如果有）
        cap_secondary = None
        if self.dual_mode and self.video_path_secondary:
            cap_secondary = cv2.VideoCapture(self.video_path_secondary)
            if not cap_secondary.isOpened():
                self.log.emit("⚠️ 无法打开侧面视频，将仅使用正面视频")
                self.dual_mode = False
                cap_secondary = None

        fps_main = cap_main.get(cv2.CAP_PROP_FPS) or 30.0
        total_main = max(1, int(cap_main.get(cv2.CAP_PROP_FRAME_COUNT)))

        self.log.emit(f"🎥 分析模式: {'双摄(侧面+正面)' if self.dual_mode else '单摄(仅侧面)'}")
        self.log.emit(f"   FPS: {fps_main:.1f} | 总帧: {total_main} | 患侧: {self.surgery_side}")

        # ── 自动检测哪侧肢体正对摄像头 ──
        self.log.emit("🔍 正在自动检测侧别...")
        detected_side = self._detect_visible_side(vision, cap_main)
        if detected_side:
            self.is_healthy_video = (detected_side != self.surgery_side)
            self.log.emit(
                f"✅ 检测到 {detected_side}侧朝向摄像头 → "
                f"识别为【{'健侧' if self.is_healthy_video else '患侧'}】视频"
            )
            # 根据实际可见侧重新映射关键点
            if detected_side == "左":
                self.aff_hip, self.aff_knee, self.aff_ankle = LEFT_HIP,  LEFT_KNEE,  LEFT_ANKLE
                self.hlt_hip, self.hlt_knee, self.hlt_ankle = RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE
            else:
                self.aff_hip, self.aff_knee, self.aff_ankle = RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE
                self.hlt_hip, self.hlt_knee, self.hlt_ankle = LEFT_HIP,  LEFT_KNEE,  LEFT_ANKLE
            self._detected_side = detected_side
        else:
            self.is_healthy_video = False
            self._detected_side = self.surgery_side
            self.log.emit("⚠️ 无法自动判断侧别，按默认侧别分析")
        # ─────────────────────────────────────

        aff_angles, hlt_angles = [], []
        aff_kp_list, hlt_kp_list = [], []  # B2: 存储关键点用于COM轨迹GRF
        aff_foot_list, hlt_foot_list = [], []  # v7.1: 足部关键点用于COP估算
        aff_kp33_list, hlt_kp33_list = [], []  # v7.1: 33关键点
        body_height = self.seg.height_cm if hasattr(self.seg, 'height_cm') else 170.0

        # ── 标定物像素校准 ──
        if self._marker_detector is not None:
            self.log.emit("🔍 搜索绿色标定物进行像素校准...")
            calib_frames = []
            for _ in range(min(30, total_main)):
                ret, cf = cap_main.read()
                if ret: calib_frames.append(cf)
                else: break
            cap_main.set(cv2.CAP_PROP_POS_FRAMES, 0)
            if calib_frames and self._marker_detector.calibrate_multi_frame(calib_frames):
                self._marker_px_per_m = self._marker_detector.stable_px_per_m
                self.log.emit(
                    f"✅ 标定成功: {self._marker_px_per_m:.0f} px/m "
                    f"({self._marker_detector.mm_per_pixel:.2f} mm/px)"
                )
            else:
                self.log.emit("⚠️ 未检测到有效标定物，退回身高估算")

        gait_aff = GaitPhaseDetector(fps_main, body_height, px_per_m=self._marker_px_per_m)
        gait_hlt = GaitPhaseDetector(fps_main, body_height, px_per_m=self._marker_px_per_m)
        low_conf = 0
        last_prog = -1

        for idx in range(total_main):
            if not self._running:
                break
            
            ret_front, frame_main = cap_main.read()
            if not ret_front:
                break

            # 读取侧面视频帧（如果有）
            frame_secondary = None
            if cap_secondary is not None:
                ret_side, frame_secondary = cap_secondary.read()
                if not ret_side:
                    frame_secondary = None

            # 处理正面视频（用于步态周期）
            try:
                res_front = vision.process_frame(frame_main)
            except Exception:
                res_front = None

            aff_angle = 0.0
            hlt_angle = 0.0
            
            if res_front is not None:
                kp_front = res_front['keypoints']
                aff_kp_list.append(kp_front.copy())  # B2: 存储患侧kp用于COM轨迹
                hlt_kp_list.append(kp_front.copy())  # B2: 存储健侧kp（同一帧）
                # v7.1: 收集足部关键点和33关键点（MediaPipe扩展）
                aff_foot_list.append(
                    res_front.get("foot_keypoints") if "foot_keypoints" in res_front else None
                )
                hlt_foot_list.append(
                    res_front.get("foot_keypoints") if "foot_keypoints" in res_front else None
                )
                aff_kp33_list.append(
                    res_front.get("keypoints_33", np.zeros((33, 2), dtype=np.float32)).copy()
                    if "keypoints_33" in res_front else None
                )
                hlt_kp33_list.append(
                    res_front.get("keypoints_33", np.zeros((33, 2), dtype=np.float32)).copy()
                    if "keypoints_33" in res_front else None
                )
                draw_skeleton(frame_main, kp_front)

                aff_hip_pt   = kp_front[self.aff_hip]
                aff_knee_pt  = kp_front[self.aff_knee]
                aff_ankle_pt = kp_front[self.aff_ankle]
                hlt_hip_pt   = kp_front[self.hlt_hip]
                hlt_knee_pt  = kp_front[self.hlt_knee]
                hlt_ankle_pt = kp_front[self.hlt_ankle]

                # 患侧步态数据（从正面视频）
                if aff_hip_pt[0] > 0 and aff_knee_pt[0] > 0 and aff_ankle_pt[0] > 0:
                    # 正面原始角度
                    front_angle = knee_flexion_angle(aff_hip_pt, aff_knee_pt, aff_ankle_pt)

                    # 侧面关键点（如果有）
                    side_kp = None
                    side_angle = None
                    if frame_secondary is not None:
                        try:
                            res_side = vision_side.process_frame(frame_secondary)
                            if res_side is not None:
                                side_kp = res_side['keypoints']
                                draw_skeleton(frame_secondary, side_kp)
                                s_hip   = side_kp[self.aff_hip]
                                s_knee  = side_kp[self.aff_knee]
                                s_ankle = side_kp[self.aff_ankle]
                                if s_hip[0] > 0 and s_knee[0] > 0 and s_ankle[0] > 0:
                                    side_angle = knee_flexion_angle(s_hip, s_knee, s_ankle)
                                    cv2.putText(frame_secondary, f"患:{side_angle:.0f}°",
                                                (int(s_knee[0])+8, int(s_knee[1])-15),
                                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0,80,255), 2)
                        except Exception:
                            pass

                    # 使用融合引擎计算最优角度
                    aff_angle = self.fusion_engine.fuse_frame(
                        front_kp=kp_front if front_angle > 0 else None,
                        side_kp=side_kp,
                        side_indices=(self.aff_hip, self.aff_knee, self.aff_ankle),
                        front_angle_raw=front_angle,
                        side_angle_raw=side_angle
                    )

                    cv2.putText(frame_main, f"患:{aff_angle:.0f}°",
                                (int(aff_knee_pt[0])+8, int(aff_knee_pt[1])-15),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0,80,255), 2)
                    
                    # 步态数据 — 用头部关键点（鼻/眼）计算体高像素，排除髋部以免半身高度导致步速虚高
                    all_y = [kp_front[i][1] for i in [NOSE, LEFT_EYE, RIGHT_EYE] if kp_front[i][0] > 0]
                    if all_y:
                        head_y = min(all_y)
                        h_px = abs(float(aff_ankle_pt[1]) - float(head_y))
                    else:
                        h_px = 0
                    gait_aff.add_frame(float(aff_ankle_pt[1]), float(aff_hip_pt[0]), h_px)
                else:
                    low_conf += 1
                    gait_aff.add_frame(0.0, 0.0, 0.0)

                # 健侧数据
                if hlt_hip_pt[0] > 0 and hlt_knee_pt[0] > 0 and hlt_ankle_pt[0] > 0:
                    hlt_angle = knee_flexion_angle(hlt_hip_pt, hlt_knee_pt, hlt_ankle_pt)
                    cv2.putText(frame_main, f"健:{hlt_angle:.0f}°",
                                (int(hlt_knee_pt[0])+8, int(hlt_knee_pt[1])-15),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0,200,80), 2)
                    gait_hlt.add_frame(float(hlt_ankle_pt[1]), float(hlt_hip_pt[0]), 0.0)
                else:
                    gait_hlt.add_frame(0.0, 0.0, 0.0)
            else:
                low_conf += 1
                gait_aff.add_frame(0.0, 0.0, 0.0)
                gait_hlt.add_frame(0.0, 0.0, 0.0)

            aff_angles.append(aff_angle)
            hlt_angles.append(hlt_angle)

            # 发送帧用于显示
            # frame_main = 侧面视频（主摄），frame_secondary = 正面视频（副摄）
            self.frame_ready.emit(frame_main.copy())
            if frame_secondary is not None:
                self.frame_secondary_ready.emit(frame_secondary)

            prog = int((idx + 1) / total_main * 100)
            if prog != last_prog:
                self.progress.emit(prog)
                last_prog = prog

        cap_main.release()
        if cap_secondary:
            cap_secondary.release()

        # 步态分析
        gait_aff.analyze()
        gait_hlt.analyze()
        gait_m_aff = gait_aff.get_gait_metrics()
        gait_m_hlt = gait_hlt.get_gait_metrics()

        # 检查角度是否异常（可能是正面拍摄）
        if gait_m_aff.get('gait_speed_ms', 0) < 0.1:
            self.log.emit("⚠️ 检测到步速异常偏低，请确认使用了正确的拍摄角度")
        if max(aff_angles) < 30:
            self.log.emit("⚠️ 膝关节屈曲角度异常偏低（<30°），请确认拍摄角度为侧面90°")
            self.log.emit("💡 提示：侧面视频需与患者步行方向垂直，全身可见")

        # 生物力学计算
        engine = BiomechEngine(self.seg, self.position)
        bio_aff = engine.process(
            aff_angles,
            fps_main,
            frame_phases=gait_aff.frame_phases if len(gait_aff.frame_phases) == len(aff_angles) else None,
            gait_speed_ms=gait_m_aff.get('gait_speed_ms', 1.0),
            cadence_steps_per_min=gait_m_aff.get('cadence_steps_per_min', 100),
            keypoints_sequence=aff_kp_list,
            pixel_scales=(  # 标定物优先
                [1.0/self._marker_px_per_m] * len(angles_aff)
                if self._marker_px_per_m else None
            ),
            foot_keypoints_sequence=aff_foot_list,   # v7.1: COP力臂估算
            keypoints_33_sequence=aff_kp33_list,      # v7.1: 33关键点传递
        )
        bio_hlt = engine.process(
            hlt_angles,
            fps_main,
            frame_phases=gait_hlt.frame_phases if len(gait_hlt.frame_phases) == len(hlt_angles) else None,
            gait_speed_ms=gait_m_hlt.get('gait_speed_ms', 1.0),
            cadence_steps_per_min=gait_m_hlt.get('cadence_steps_per_min', 100),
            keypoints_sequence=hlt_kp_list,
            pixel_scales=(  # 标定物优先
                [1.0/self._marker_px_per_m] * len(angles_aff)
                if self._marker_px_per_m else None
            ),
            foot_keypoints_sequence=hlt_foot_list,   # v7.1: COP力臂估算
            keypoints_33_sequence=hlt_kp33_list,      # v7.1: 33关键点传递
        )
        
        # 肌肉力量估算
        ms_aff = estimate_muscle_strength(bio_aff, self.seg)

        bio_aff_with_strength = {**bio_aff, **ms_aff}

        # LSI计算（只计算一次）
        lsi_torq = calculate_lsi(bio_aff.get('peak_ext_torque', 0), bio_hlt.get('peak_ext_torque', 0))
        lsi_flex = calculate_lsi(bio_aff.get('max_flexion', 0), bio_hlt.get('max_flexion', 0))
        lsi_speed = calculate_lsi(
            gait_m_aff.get('gait_speed_ms', 0),
            gait_m_hlt.get('gait_speed_ms', 0)
        ) if gait_m_hlt.get('gait_speed_ms', 0) > 0 else {"lsi": 0.0, "flag": "❓"}

        # 生成临床结论（放在LSI计算之后）
        clinical = generate_clinical_conclusion(
            bio_aff_with_strength,
            lsi_torq,
            self.seg,
            gait_metrics=gait_m_aff,
            functional_lsi=0.0  # I5: 闭链LSI由CKC线程单独传入，此处占位
        )

        self.log.emit(
            f"✅ 分析完成 | "
            f"患侧屈曲:{bio_aff.get('max_flexion', 0):.0f}° "
            f"健侧屈曲:{bio_hlt.get('max_flexion', 0):.0f}° | "
            f"力矩LSI:{lsi_torq['lsi']:.1f}% {lsi_torq['flag']}"
        )

        result = {
            **bio_aff,
            **ms_aff,
            "clinical_conclusion": clinical,
            "side_analyzed":   getattr(self, '_detected_side', self.surgery_side),
            "is_healthy_side": getattr(self, 'is_healthy_video', False),
            "body_weight":     self.seg.bw,
            "quad_strength":   ms_aff["quad"],
            "ham_strength":    ms_aff["ham"],
            "gastroc_strength": ms_aff["gastroc"],
            "camera_mode":     "dual" if self.dual_mode else "side_only",
            "fps":             fps_main,
            "low_conf_frames": low_conf,
            "surgery_type":    self.seg.surgery_type,
            "marker_calibrated": self._marker_detector is not None
                                  and self._marker_detector.is_calibrated,
            "marker_px_per_m":   self._marker_px_per_m,
            **gait_m_aff,
            "healthy": {
                **bio_hlt,
                "gait_metrics": gait_m_hlt,
            },
            "lsi":               lsi_torq["lsi"],
            "lsi_video":         lsi_torq["lsi"],
            "lsi_torque":        lsi_torq,
            "lsi_flexion":       lsi_flex,
            "lsi_gait_speed":    lsi_speed,
            "bilateral": {
                "aff_peak_ext_torque":  bio_aff.get("peak_ext_torque", 0),
                "hlt_peak_ext_torque":  bio_hlt.get("peak_ext_torque", 0),
                "aff_max_flexion":      bio_aff.get("max_flexion", 0),
                "hlt_max_flexion":      bio_hlt.get("max_flexion", 0),
                "aff_gait_speed":       gait_m_aff.get("gait_speed_ms", 0),
                "hlt_gait_speed":       gait_m_hlt.get("gait_speed_ms", 0),
                "aff_peak_angular_vel": bio_aff.get("peak_angular_vel", 0),
                "hlt_peak_angular_vel": bio_hlt.get("peak_angular_vel", 0),
            },
        }
        self.finished.emit(result)

