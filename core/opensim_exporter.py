import os
import numpy as np
from datetime import datetime

class OpenSimExporter:
    """
    将视频分析结果导出为 OpenSim 标准格式：
    - .mot  (Motion文件)    关节角度时序，供逆动力学分析
    - .trc  (Track文件)     三维标记点坐标，供正向/逆向分析
    - .sto  (Storage文件)   力矩时序
    导出后可直接在 OpenSim 中打开运行静态优化，获取各肌肉独立受力。
    """

    @staticmethod
    def export_mot(bio: dict, patient_name: str, out_dir: str) -> str:
        """导出 .mot 关节角度文件"""
        os.makedirs(out_dir, exist_ok=True)
        t = bio.get("t", [])
        ang = bio.get("angle_smooth", [])
        if not t:
            return ""
        fname = os.path.join(out_dir, f"{patient_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_knee.mot")
        with open(fname, "w") as f:
            f.write(f"Coordinates\nnRows={len(t)}\nnColumns=2\n")
            f.write("inDegrees=yes\n\n")
            f.write("endheader\n")
            f.write("time\tknee_angle_r\n")
            for ti, ai in zip(t, ang):
                f.write(f"{ti:.4f}\t{ai:.4f}\n")
        return fname

    @staticmethod
    def export_trc(keypoints_3d: list, fps: float, patient_name: str, out_dir: str) -> str:
        """
        导出 .trc 标记点文件（三维坐标）。
        keypoints_3d: [ [hip_x,hip_y,hip_z, knee_x,knee_y,knee_z, ankle_x,ankle_y,ankle_z], ... ]
        """
        os.makedirs(out_dir, exist_ok=True)
        fname = os.path.join(out_dir, f"{patient_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_markers.trc")
        markers = ["Hip", "Knee", "Ankle"]
        with open(fname, "w") as f:
            f.write("PathFileType\t4\t(X/Y/Z)\tmarkers.trc\n")
            f.write(f"DataRate\tCameraRate\tNumFrames\tNumMarkers\tUnits\tOrigDataRate\tOrigDataStartFrame\tOrigNumFrames\n")
            f.write(f"{fps:.1f}\t{fps:.1f}\t{len(keypoints_3d)}\t{len(markers)}\tmm\t{fps:.1f}\t1\t{len(keypoints_3d)}\n")
            f.write("Frame#\tTime\t")
            for m in markers:
                f.write(f"{m}\t\t\t")
            f.write("\n\t\t")
            for _ in markers:
                f.write("X\tY\tZ\t")
            f.write("\n")
            for i, kp in enumerate(keypoints_3d):
                f.write(f"{i+1}\t{i/fps:.4f}\t")
                for j in range(len(markers)):
                    base = j * 3
                    x = kp[base]   if len(kp) > base   else 0.0
                    y = kp[base+1] if len(kp) > base+1 else 0.0
                    z = kp[base+2] if len(kp) > base+2 else 0.0
                    f.write(f"{x:.2f}\t{y:.2f}\t{z:.2f}\t")
                f.write("\n")
        return fname

    @staticmethod
    def export_sto(bio: dict, patient_name: str, out_dir: str) -> str:
        """导出 .sto 力矩时序文件"""
        os.makedirs(out_dir, exist_ok=True)
        t = bio.get("t", [])
        torq = bio.get("torque_net", [])
        if not t:
            return ""
        fname = os.path.join(out_dir, f"{patient_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_torque.sto")
        with open(fname, "w") as f:
            f.write(f"Generalized Forces\nnRows={len(t)}\nnColumns=2\n")
            f.write("inDegrees=no\n\n")
            f.write("endheader\n")
            f.write("time\tknee_moment_r\n")
            for ti, mi in zip(t, torq):
                f.write(f"{ti:.4f}\t{mi:.4f}\n")
        return fname

    @staticmethod
    def export_all(bio: dict, kp3d: list, fps: float, patient_name: str, export_dir: str = None) -> dict:
        """一键导出全部文件"""
        if export_dir is None:
            export_dir = "exports/opensim_tmp"  # 默认路径
        os.makedirs(export_dir, exist_ok=True)
        mot = OpenSimExporter.export_mot(bio, patient_name, export_dir)
        sto = OpenSimExporter.export_sto(bio, patient_name, export_dir)
        trc = ""
        if kp3d:
            trc = OpenSimExporter.export_trc(kp3d, fps, patient_name, export_dir)
        return {"mot": mot, "sto": sto, "trc": trc, "dir": export_dir}