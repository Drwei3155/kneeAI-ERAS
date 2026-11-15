"""
geometry.py — 角度计算工具

提供统一的膝关节屈曲角度计算和通用三点角度计算。
所有角度返回原始值：伸直 = 0°，屈曲 90° = 90°。
"""

import numpy as np


def calculate_angle(p1, p2, p3) -> float:
    """通用三点角度计算。

    以 p2 为顶点，计算向量 p1->p2 与 p3->p2 的夹角。
    返回原始角度 [0, 180]（伸直=0°，完全折叠=180°）。
    """
    v1 = np.array(p1) - np.array(p2)
    v2 = np.array(p3) - np.array(p2)
    cos_theta = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
    return float(np.degrees(np.arccos(np.clip(cos_theta, -1.0, 1.0))))


def knee_flexion_angle(hip, knee, ankle) -> float:
    """计算膝关节屈曲角度。

    参数为髋、膝、踝三点坐标（Nx2 array 或 tuple），
    返回原始屈膝角度：伸直 = 0°，屈曲 90° = 90°。
    """
    return calculate_angle(hip, knee, ankle)
