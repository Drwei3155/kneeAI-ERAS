"""
constants.py — 集中常量定义

COCO 关键点索引、骨架连接、生物力学常数、术后分期。
"""

# ── COCO 关键点索引 ──
NOSE = 0
LEFT_EYE = 1;  RIGHT_EYE = 2
LEFT_EAR = 3;  RIGHT_EAR = 4
LEFT_SHOULDER = 5;  RIGHT_SHOULDER = 6
LEFT_ELBOW = 7;     RIGHT_ELBOW = 8
LEFT_WRIST = 9;     RIGHT_WRIST = 10
LEFT_HIP = 11;      RIGHT_HIP = 12
LEFT_KNEE = 13;     RIGHT_KNEE = 14
LEFT_ANKLE = 15;    RIGHT_ANKLE = 16

# ── MediaPipe BlazePose 33 关键点索引 ──
MP_NOSE = 0
MP_LEFT_EYE_INNER = 1;   MP_RIGHT_EYE_INNER = 4
MP_LEFT_EYE = 2;          MP_RIGHT_EYE = 5
MP_LEFT_EYE_OUTER = 3;    MP_RIGHT_EYE_OUTER = 6
MP_LEFT_EAR = 7;          MP_RIGHT_EAR = 8
MP_MOUTH_LEFT = 9;        MP_MOUTH_RIGHT = 10
MP_LEFT_SHOULDER = 11;    MP_RIGHT_SHOULDER = 12
MP_LEFT_ELBOW = 13;       MP_RIGHT_ELBOW = 14
MP_LEFT_WRIST = 15;       MP_RIGHT_WRIST = 16
MP_LEFT_PINKY = 17;       MP_RIGHT_PINKY = 18
MP_LEFT_INDEX = 19;       MP_RIGHT_INDEX = 20
MP_LEFT_THUMB = 21;       MP_RIGHT_THUMB = 22
MP_LEFT_HIP = 23;         MP_RIGHT_HIP = 24
MP_LEFT_KNEE = 25;        MP_RIGHT_KNEE = 26
MP_LEFT_ANKLE = 27;       MP_RIGHT_ANKLE = 28
MP_LEFT_HEEL = 29;        MP_RIGHT_HEEL = 30
MP_LEFT_FOOT_INDEX = 31;  MP_RIGHT_FOOT_INDEX = 32

# ── 足部关键点分组（用于 COP 估算和步态分析）──
MP_FOOT_KEYPOINTS = {
    "left":  {"ankle": 27, "heel": 29, "toe": 31},
    "right": {"ankle": 28, "heel": 30, "toe": 32},
}

# ── COCO ↔ MediaPipe 双向映射 ──
COCO_TO_MP_IDX = {
    0:0, 1:2, 2:5, 3:7, 4:8, 5:11, 6:12,
    7:13, 8:14, 9:15, 10:16, 11:23, 12:24,
    13:25, 14:26, 15:27, 16:28,
}
MP_TO_COCO_IDX = {v: k for k, v in COCO_TO_MP_IDX.items()}

# ── 骨架连接定义 ──
SKELETON = [
    (NOSE, LEFT_EYE), (NOSE, RIGHT_EYE),
    (LEFT_EYE, LEFT_EAR), (RIGHT_EYE, RIGHT_EAR),
    (LEFT_SHOULDER, RIGHT_SHOULDER),
    (LEFT_SHOULDER, LEFT_HIP), (RIGHT_SHOULDER, RIGHT_HIP),
    (LEFT_HIP, RIGHT_HIP),
    (LEFT_SHOULDER, LEFT_ELBOW), (LEFT_ELBOW, LEFT_WRIST),
    (RIGHT_SHOULDER, RIGHT_ELBOW), (RIGHT_ELBOW, RIGHT_WRIST),
    (LEFT_HIP, LEFT_KNEE), (LEFT_KNEE, LEFT_ANKLE),
    (RIGHT_HIP, RIGHT_KNEE), (RIGHT_KNEE, RIGHT_ANKLE),
]

SKELETON_COLORS = {
    (NOSE, LEFT_EYE): (255, 200, 0), (NOSE, RIGHT_EYE): (255, 200, 0),
    (LEFT_EYE, LEFT_EAR): (255, 200, 0), (RIGHT_EYE, RIGHT_EAR): (255, 200, 0),
    (LEFT_SHOULDER, RIGHT_SHOULDER): (0, 255, 0),
    (LEFT_SHOULDER, LEFT_HIP): (0, 255, 0), (RIGHT_SHOULDER, RIGHT_HIP): (0, 255, 0),
    (LEFT_HIP, RIGHT_HIP): (0, 255, 0),
    (LEFT_SHOULDER, LEFT_ELBOW): (255, 128, 0), (LEFT_ELBOW, LEFT_WRIST): (255, 128, 0),
    (RIGHT_SHOULDER, RIGHT_ELBOW): (255, 128, 0), (RIGHT_ELBOW, RIGHT_WRIST): (255, 128, 0),
    (LEFT_HIP, LEFT_KNEE): (0, 128, 255), (LEFT_KNEE, LEFT_ANKLE): (0, 128, 255),
    (RIGHT_HIP, RIGHT_KNEE): (0, 200, 255), (RIGHT_KNEE, RIGHT_ANKLE): (0, 200, 255),
}

# ── Winter 2009 (ISBN 978-0-470-39818-0) 体段参数常数 (Ch.4 Table 4.1, adapted from Dempster 1955) ──
SHANK_MASS_RATIO = 0.0465
SHANK_COM_RATIO = 0.433
SHANK_RG_RATIO = 0.302
THIGH_MASS_RATIO = 0.1000
THIGH_COM_RATIO = 0.433
THIGH_RG_RATIO = 0.323
GRAVITY = 9.81

# ── MediaPipe 33 关键点骨架连接 ──
MP_SKELETON = [
    # 躯干
    (MP_LEFT_SHOULDER, MP_RIGHT_SHOULDER),
    (MP_LEFT_SHOULDER, MP_LEFT_HIP), (MP_RIGHT_SHOULDER, MP_RIGHT_HIP),
    (MP_LEFT_HIP, MP_RIGHT_HIP),
    # 上肢
    (MP_LEFT_SHOULDER, MP_LEFT_ELBOW), (MP_LEFT_ELBOW, MP_LEFT_WRIST),
    (MP_RIGHT_SHOULDER, MP_RIGHT_ELBOW), (MP_RIGHT_ELBOW, MP_RIGHT_WRIST),
    # 下肢
    (MP_LEFT_HIP, MP_LEFT_KNEE), (MP_LEFT_KNEE, MP_LEFT_ANKLE),
    (MP_RIGHT_HIP, MP_RIGHT_KNEE), (MP_RIGHT_KNEE, MP_RIGHT_ANKLE),
    # 足部（新增）
    (MP_LEFT_ANKLE, MP_LEFT_HEEL), (MP_LEFT_ANKLE, MP_LEFT_FOOT_INDEX),
    (MP_LEFT_HEEL, MP_LEFT_FOOT_INDEX),
    (MP_RIGHT_ANKLE, MP_RIGHT_HEEL), (MP_RIGHT_ANKLE, MP_RIGHT_FOOT_INDEX),
    (MP_RIGHT_HEEL, MP_RIGHT_FOOT_INDEX),
]

# ── 足部解剖学常数 (Winter 2009 Table 4.1, Dempster 1955) ──
FOOT_LENGTH_RATIO = 0.152       # 足长 / 身高
FOOT_MASS_RATIO = 0.0145        # 足部质量 / 体重
FOOT_COM_RATIO = 0.50           # 足部质心 / 足长（从后向前）

# ── COP 估算参数 (基于 Perry & Burnfield 2010 Gait Analysis 步态分期) ──
COP_STANCE_PHASES = {
    "heel_strike":     (0.00, 0.10),   # COP 在后跟区域
    "foot_flat":       (0.10, 0.30),   # COP 快速前移
    "mid_stance":      (0.30, 0.50),   # COP 在中足
    "heel_off":        (0.50, 0.60),   # COP 移至前足
    "toe_off":         (0.60, 0.62),   # COP 在趾端
}

# ── 人体测量学常数 (Winter 2009, Dempster 1955) ──
EXPECTED_HIP_WIDTH_RATIO = 0.185       # 髋宽 / 身高
EXPECTED_SHOULDER_WIDTH_RATIO = 0.225

# ── 术后康复分期定义 (Adams 2012: 10.2519/jospt.2012.3871; APTA CPG 2020: 10.1093/ptj/pzaa099) ──
POST_OP_STAGES = {
    "急性期":    {"weeks": (0, 4),    "color": "#ef4444", "label": "0-4周"},
    "亚急性期":  {"weeks": (4, 12),   "color": "#f97316", "label": "4-12周"},
    "功能恢复期": {"weeks": (12, 24),  "color": "#eab308", "label": "3-6月"},
    "功能强化期": {"weeks": (24, 9999), "color": "#22c55e", "label": ">6月"},
}
