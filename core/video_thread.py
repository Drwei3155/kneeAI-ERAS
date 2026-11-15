import cv2
import numpy as np
from PySide6.QtCore import Signal

from utils.constants import (
    NOSE, LEFT_EYE, RIGHT_EYE, LEFT_EAR, RIGHT_EAR,
    LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_ELBOW, RIGHT_ELBOW,
    LEFT_WRIST, RIGHT_WRIST, LEFT_HIP, RIGHT_HIP,
    LEFT_KNEE, RIGHT_KNEE, LEFT_ANKLE, RIGHT_ANKLE,
)
from utils.thread_base import BaseAnalysisThread
from utils.geometry import knee_flexion_angle
from core.vision_engine import VisionEngine
from core.biomech_engine import BiomechEngine, estimate_muscle_strength
from core.dual_camera import DualCameraCalibrator
from core.fusion_engine import AngleFusionEngine
from core.clinical_conclusion import generate_clinical_conclusion
from core.calibration_marker import CalibrationMarkerDetector
from core.gait_analyzer import (  # 无 Qt 依赖，提取至独立模块
    GaitPhaseDetector, SmartSideDetector, draw_skeleton,
)


# ══════════════════════════════════════════════════════════════
#  视频分析线程
# ══════════════════════════════════════════════════════════════
class VideoAnalysisThread(BaseAnalysisThread):
    main_frame_ready = Signal(np.ndarray)
    side_frame_ready = Signal(np.ndarray)

    def __init__(self, model, path_main, path_side, seg,
                 side='左', calibrator=None, position='站立',
                 is_healthy_side=False,
                 use_marker_calib: bool = False):
        super().__init__()
        self.model            = model
        self.path_main        = path_main
        self.path_side        = path_side
        self.seg              = seg
        self.side             = side
        self.calibrator       = calibrator
        self.position         = position
        self.is_healthy_side  = is_healthy_side
        self.dual_mode        = bool(path_side)
        self.use_marker_calib = use_marker_calib
        self._marker_detector = CalibrationMarkerDetector() if use_marker_calib else None
        self._marker_px_per_m = None

        # 2D-3D 角度融合引擎
        body_h = seg.height_cm if seg and hasattr(seg, 'height_cm') else 170.0
        self.fusion_engine = AngleFusionEngine(temporal_sigma=2.0, height_cm=body_h)

        # BiomechEngine
        self.engine = BiomechEngine(self.seg, self.position)

        # 🆕 简化 VisionEngine 初始化
        self.vision           = VisionEngine(model)
        
        # 🆕 安全获取 kalman
        self.kalman           = getattr(self.vision, 'kalman', None)

        if side == '右':
            self.hip_idx, self.knee_idx, self.ankle_idx = RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE
        else:
            self.hip_idx, self.knee_idx, self.ankle_idx = LEFT_HIP,  LEFT_KNEE,  LEFT_ANKLE

    def _run_inner(self):
        cap = cv2.VideoCapture(self.path_main)
        if not cap.isOpened():
            self.log.emit(f"❌ 无法打开视频：{self.path_main}")
            self.finished.emit({"error": "无法打开视频文件"})
            return

        fps   = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))

        cap_side = cv2.VideoCapture(self.path_side) if self.dual_mode else None
        label    = "健侧" if self.is_healthy_side else "患侧"
        self.log.emit(f"🎥 开始分析 [{label}] | FPS:{fps:.1f} | 总帧:{total}")

        body_h_cm = getattr(self.seg, 'height_cm', 170.0)

        # ── 标定物像素校准（可选，绿色圆形标定物，间隔5cm）──
        if self._marker_detector is not None:
            self.log.emit("🔍 搜索绿色标定物进行像素校准...")
            calib_frames = []
            calib_count = min(30, total)  # 前30帧中搜索
            for _ in range(calib_count):
                ret, cf = cap.read()
                if ret:
                    calib_frames.append(cf)
                else:
                    break
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # 重置到起始帧
            if calib_frames:
                if self._marker_detector.calibrate_multi_frame(calib_frames, max_frames=30):
                    self._marker_px_per_m = self._marker_detector.stable_px_per_m
                    self.log.emit(
                        f"✅ 标定成功: {self._marker_px_per_m:.0f} px/m "
                        f"({self._marker_detector.mm_per_pixel:.2f} mm/px) "
                        f"置信度:{self._marker_detector.confidence:.2f}"
                    )
                else:
                    self.log.emit("⚠️ 未检测到有效标定物，退回身高估算")

        gait_det  = GaitPhaseDetector(fps, body_h_cm, px_per_m=self._marker_px_per_m)
        side_det  = SmartSideDetector()

        angles_2d = []
        angles_3d = []
        kp3d_list = []
        kp_sequence_list = []  # B2: 存储每帧关键点用于COM轨迹GRF
        low_conf  = 0
        kp_main_data = None
        last_prog = -1
        idx       = 0

        while cap.isOpened() and self._running:
            ret, frame = cap.read()
            if not ret:
                break

            frame_side = None
            if self.dual_mode and cap_side:
                ret_s, frame_side = cap_side.read()
                if not ret_s:
                    frame_side = None

            try:
                res = self.vision.process_frame(frame)
            except Exception as e:
                self.log.emit(f"⚠️ 第{idx}帧异常：{e}")
                res = None

            angle_2d = 0.0
            if res is not None:
                kp = res['keypoints']
                kp_main_data = kp
                kp_sequence_list.append(kp.copy())  # B2: 存储用于COM轨迹GRF
                draw_skeleton(frame, kp)
                side_det.add_frame(kp)

                hip_pt   = kp[self.hip_idx]
                knee_pt  = kp[self.knee_idx]
                ankle_pt = kp[self.ankle_idx]

                if hip_pt[0] > 0 and knee_pt[0] > 0 and ankle_pt[0] > 0:
                    front_angle = knee_flexion_angle(hip_pt, knee_pt, ankle_pt)

                    # 侧面关键点检测（如果有）
                    side_kp = None
                    side_angle = None
                    if frame_side is not None:
                        try:
                            res_s = self.vision.process_frame(frame_side)
                            if res_s:
                                side_kp = res_s['keypoints']
                                draw_skeleton(frame_side, side_kp)
                                s_hip = side_kp[self.hip_idx]
                                s_knee = side_kp[self.knee_idx]
                                s_ankle = side_kp[self.ankle_idx]
                                if s_hip[0] > 0 and s_knee[0] > 0 and s_ankle[0] > 0:
                                    side_angle = knee_flexion_angle(s_hip, s_knee, s_ankle)
                                    cv2.putText(frame_side, f"{side_angle:.0f}°",
                                                (int(s_knee[0])+10, int(s_knee[1])-20),
                                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,200,80), 2)
                        except Exception:
                            pass

                    # 使用融合引擎
                    angle_used = self.fusion_engine.fuse_frame(
                        front_kp=kp,
                        side_kp=side_kp,
                        side_indices=(self.hip_idx, self.knee_idx, self.ankle_idx),
                        front_angle_raw=front_angle,
                        side_angle_raw=side_angle
                    )

                    # 如果标定可用，用3D三角测量覆盖为黄金标准
                    if (self.dual_mode and frame_side is not None
                            and side_kp is not None and kp_main_data is not None
                            and self.calibrator and self.calibrator.is_calibrated):
                        try:
                            hip_m   = kp_main_data[self.hip_idx]
                            knee_m  = kp_main_data[self.knee_idx]
                            ankle_m = kp_main_data[self.ankle_idx]
                            hip_s   = side_kp[self.hip_idx]
                            knee_s  = side_kp[self.knee_idx]
                            ankle_s = side_kp[self.ankle_idx]
                            if (hip_s[0] > 0 and knee_s[0] > 0 and ankle_s[0] > 0
                                    and hip_m[0] > 0 and knee_m[0] > 0 and ankle_m[0] > 0):
                                pts_m = np.array([hip_m, knee_m, ankle_m])
                                pts_s = np.array([hip_s, knee_s, ankle_s])
                                pts3d = self.calibrator.triangulate_points(pts_m, pts_s)
                                a3d   = self.calibrator.compute_3d_knee_angle(
                                            pts3d[0], pts3d[1], pts3d[2])
                                if 0 < a3d < 180:
                                    angle_used = a3d
                                    angles_3d.append(a3d)
                                    kp3d_list.append(pts3d.flatten().tolist())
                        except Exception as e:
                            self.log.emit(f"⚠️ 三维重建异常：{e}")

                    cv2.putText(frame, f"{angle_used:.0f}°",
                                (int(knee_pt[0])+10, int(knee_pt[1])-20),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,0), 2)

                    nose_pt = kp[NOSE]
                    h_px = abs(float(ankle_pt[1]) - float(nose_pt[1])) if nose_pt[0] > 0 else 0.0
                    gait_det.add_frame(
                        ankle_y=float(ankle_pt[1]),
                        hip_x=float(hip_pt[0]),
                        full_body_height_px=h_px
                    )
                else:
                    low_conf += 1
                    angle_used = self.fusion_engine.fuse_frame(None, None, (), 0.0, None)
                    gait_det.add_frame(ankle_y=0.0, hip_x=0.0, full_body_height_px=0.0)
                    cv2.putText(frame, "低置信度", (10,30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)
            else:
                low_conf += 1
                kp_main_data = None
                angle_used = self.fusion_engine.fuse_frame(None, None, (), 0.0, None)
                gait_det.add_frame(ankle_y=0.0, hip_x=0.0, full_body_height_px=0.0)
                cv2.putText(frame, "未检测到人体", (10,30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 2)

            self.main_frame_ready.emit(frame.copy())

            if frame_side is not None:
                self.side_frame_ready.emit(frame_side.copy())

            angles_2d.append(angle_used)
            idx += 1

            prog = int(idx / total * 100)
            if prog != last_prog:
                self.progress.emit(prog)
                last_prog = prog

        cap.release()
        if cap_side:
            cap_side.release()

        gait_ok = gait_det.analyze()
        gait_metrics = gait_det.get_gait_metrics()
        if gait_ok:
            self.log.emit(
                f"📊 步态分析：{gait_metrics['n_steps']}步 | "
                f"步速{gait_metrics['gait_speed_ms']:.2f}m/s | "
                f"步频{gait_metrics['cadence_steps_per_min']:.0f}步/min | "
                f"支撑相{gait_metrics['mean_stance_pct']:.0f}%"
            )

        side_suggest = side_det.suggest()
        if side_suggest["confidence"] > 55 and side_suggest["suggested_side"] != self.side:
            self.log.emit(
                f"💡 侧别提示：检测到{side_suggest['suggested_side']}侧可见性更好 "
                f"（{side_suggest['reason']}），当前分析侧：{self.side}"
            )

        use_3d        = len(angles_3d) > 20
        final_angles  = angles_3d if use_3d else angles_2d
        camera_mode   = "dual_3d" if use_3d else ("dual_2d" if self.dual_mode else "single")

        frame_phases = gait_metrics.get("frame_phases", [])
        if len(frame_phases) != len(final_angles):
            frame_phases = []

        # 🆕 现在这个方法已经存在了
        phase_angles = gait_det.get_phase_angles(final_angles) if frame_phases else {}

        bio = self.engine.process(
            final_angles,
            fps,
            frame_phases=frame_phases if frame_phases else None,
            gait_speed_ms=gait_metrics.get('gait_speed_ms', 1.0),
            cadence_steps_per_min=gait_metrics.get('cadence_steps_per_min', 100),
            keypoints_sequence=kp_sequence_list,  # B2: 激活COM轨迹混合GRF
            pixel_scales=(  # 标定物优先, 退回到身高估算
                [1.0/self._marker_px_per_m] * len(final_angles)
                if self._marker_px_per_m else None
            )
        )
        
        ms = estimate_muscle_strength(bio, self.seg)

        bio_with_strength = {**bio, **ms}
        lsi_empty = {"lsi": 0, "flag": "❓"}
        clinical = generate_clinical_conclusion(
            bio_with_strength,
            lsi_empty,
            self.seg,
            gait_metrics=gait_metrics,
            functional_lsi=0.0
        )

        sym = min(100.0, bio.get("max_flexion", 0) / 135.0 * 100.0)

        conf_warn = (f"⚠️ {low_conf}帧低置信度（已插值）"
                     if low_conf > 0 else "✅ 全帧置信度良好")
        self.log.emit(
            f"✅ 分析完成 | 模式:{camera_mode} | 侧:{self.side}({label}) "
            f"| 帧:{len(final_angles)} | FPS:{fps:.1f} | {conf_warn}"
        )

        result = {
            **bio, **ms,
            "clinical_conclusion": clinical,
            "symmetry_index":  sym,
            "body_weight":     self.seg.bw,
            "quad_strength":   ms["quad"],
            "ham_strength":    ms["ham"],
            "gastroc_strength": ms["gastroc"],
            "plantar_strength": ms["plantar"],
            "camera_mode":     camera_mode,
            "side_analyzed":   self.side,
            "is_healthy_side": self.is_healthy_side,
            "kp3d_list":       kp3d_list,
            "fps":             fps,
            "low_conf_frames": low_conf,
            "surgery_type":    getattr(self.seg, 'surgery_type', 'ACLR'),
            "hq_target":       ms.get("hq_target", 60.0),
            "marker_calibrated": self._marker_detector is not None
                                  and self._marker_detector.is_calibrated,
            "marker_px_per_m":   self._marker_px_per_m,
            "marker_confidence": (self._marker_detector.confidence
                                  if self._marker_detector else 0.0),
            **gait_metrics,
            **phase_angles,
            "side_suggestion": side_suggest,
        }
        self.finished.emit(result)
