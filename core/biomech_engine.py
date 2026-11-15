import numpy as np
from pathlib import Path
from typing import Optional
from scipy.signal import savgol_filter
from scipy.integrate import cumulative_trapezoid as cumtrapz
from scipy.stats import norm as sp_norm

from utils.constants import (
    SHANK_MASS_RATIO, SHANK_COM_RATIO, SHANK_RG_RATIO,
    THIGH_MASS_RATIO, THIGH_COM_RATIO, THIGH_RG_RATIO,
    GRAVITY, POST_OP_STAGES,
)

# ══════════════════════════════════════════════════════════════
#  正常值参考数据库（基于 Liu et al. 2025 中国健康成人常模 2208例）
#  来源: Front Bioeng Biotechnol 13:1573267 (2025)
#  单位: N·m / kg 体重 (PT/BW%)
# ══════════════════════════════════════════════════════════════
NORMATIVE_TORQUE = {
    ("男", "20-40"): {"mean": 2.390, "std": 0.482, "p25": 2.07, "p50": 2.39, "p75": 2.71},
    ("男", "41-60"): {"mean": 2.010, "std": 0.381, "p25": 1.76, "p50": 2.01, "p75": 2.27},
    ("男", "61-80"): {"mean": 1.784, "std": 0.333, "p25": 1.56, "p50": 1.78, "p75": 2.01},
    ("女", "20-40"): {"mean": 2.020, "std": 0.387, "p25": 1.76, "p50": 2.02, "p75": 2.28},
    ("女", "41-60"): {"mean": 1.747, "std": 0.340, "p25": 1.52, "p50": 1.75, "p75": 1.98},
    ("女", "61-80"): {"mean": 1.427, "std": 0.238, "p25": 1.27, "p50": 1.43, "p75": 1.59},
}

# ══════════════════════════════════════════════════════════════
#  手术类型特异性力矩/肌力修正系数
#  来源: 综合 Cristiani 2020, Singla 2023, Raj 2024 等
# ══════════════════════════════════════════════════════════════
# 伸肌系数: 反映手术对股四头肌机制的影响
TORQUE_RATIO_EXT_BY_SURGERY = {
    "全膝置换(TKA)":  0.85,   # 髌骨外翻/股四头肌机制破坏 (Singla 2023)
    "单髁置换(UKA)":  0.95,   # 创伤小，股四头肌影响轻微
    "ACL重建":       0.92,   # 股四头肌间接影响 (Raj 2024, HT graft)
    "PCL重建术":     0.90,   # 类似ACLR
    "半月板修复":     1.00,   # 无肌肉/肌腱切取
    "其他":          0.95,
}
# 屈肌系数: 反映手术对腘绳肌的影响（ACL取腱后持续缺陷）
TORQUE_RATIO_FLEX_BY_SURGERY = {
    "全膝置换(TKA)":  0.90,   # 疼痛抑制，非直接损伤
    "单髁置换(UKA)":  0.95,
    "ACL重建":       0.80,   # HT取腱 → 腘绳肌持续减弱，LSI~89%@24mo (Cristiani 2020)
    "PCL重建术":     0.85,
    "半月板修复":     1.00,
    "其他":          0.95,
}
# H/Q 目标值按术式+年龄分层
# 主要参考: Liu 2025 (n=2208, 中国非运动员, F/E比不随年龄显著变化, 基线≈0.50-0.55)
# 次要参考: Loeza Magaña 2023 (非运动员60°/s H/Q≈0.50-0.53); Moon 2016 (TKA Meta);
#             Cristiani 2020 (ACLR HT graft); Kellis 2023 (系统综述: 常规H/Q=0.52-0.67)
# 注意: 原参考Owoeye 2024(n=94运动员,H/Q≈0.60-0.65)已弃用 — 运动员H/Q显著高于非运动员
#   TKA术后股四头肌损失是腘绳肌2-3倍 → H/Q反而升高(Moon 2016) → 目标应低于健康基线
HQ_NORM_BY_SURGERY_AGE = {
    "全膝置换(TKA)": {"<40": 0.52, "40-60": 0.50, ">60": 0.48},
    "单髁置换(UKA)": {"<40": 0.53, "40-60": 0.51, ">60": 0.50},
    "ACL重建":      {"<40": 0.50, "40-60": 0.48, ">60": 0.45},  # HT取腱-20%(Cristiani 2020)
    "PCL重建术":    {"<40": 0.53, "40-60": 0.50, ">60": 0.48},
    "半月板修复":   {"<40": 0.55, "40-60": 0.53, ">60": 0.50},  # 无肌肉损伤→最接近健康基线
    "其他":         {"<40": 0.55, "40-60": 0.52, ">60": 0.50},  # Liu 2025 中国非运动员健康基线
}

NORMATIVE_GAIT_SPEED = {
    ("男", "20-40"): {"mean": 1.46, "std": 0.19},
    ("男", "41-60"): {"mean": 1.41, "std": 0.20},
    ("男", "61-80"): {"mean": 1.26, "std": 0.22},
    ("女", "20-40"): {"mean": 1.38, "std": 0.18},
    ("女", "41-60"): {"mean": 1.35, "std": 0.19},
    ("女", "61-80"): {"mean": 1.18, "std": 0.20},
}

NORMATIVE_CADENCE = {
    ("男", "20-40"): {"mean": 113, "std": 9},
    ("男", "41-60"): {"mean": 111, "std": 10},
    ("男", "61-80"): {"mean": 107, "std": 11},
    ("女", "20-40"): {"mean": 118, "std": 9},
    ("女", "41-60"): {"mean": 116, "std": 10},
    ("女", "61-80"): {"mean": 110, "std": 11},
}


STAGE_TARGETS = {
    "全膝置换(TKA)": {
        "急性期":    {"rom": 90,  "lsi": 50, "gait_speed": 0.5, "cadence": 80,
                     "desc": "CPM被动ROM、早期部分负重、消肿"},
        "亚急性期":  {"rom": 110, "lsi": 60, "gait_speed": 0.7, "cadence": 95,
                     "desc": "主动ROM训练、步态训练、目标脱拐"},
        "功能恢复期":{"rom": 120, "lsi": 75, "gait_speed": 0.9, "cadence": 105,
                     "desc": "渐进抗阻（30°-90°）、上下楼梯训练"},
        "功能强化期":{"rom": 130, "lsi": 85, "gait_speed": 1.1, "cadence": 110,
                     "desc": "全功能恢复、社区步行能力"},
    },
    "单髁置换(UKA)": {
        "急性期":    {"rom": 100, "lsi": 55, "gait_speed": 0.6, "cadence": 85,
                     "desc": "早期负重、ROM训练"},
        "亚急性期":  {"rom": 115, "lsi": 65, "gait_speed": 0.8, "cadence": 100,
                     "desc": "步态训练、开链肌力训练"},
        "功能恢复期":{"rom": 125, "lsi": 80, "gait_speed": 1.0, "cadence": 108,
                     "desc": "功能性训练、日常活动恢复"},
        "功能强化期":{"rom": 135, "lsi": 90, "gait_speed": 1.2, "cadence": 112,
                     "desc": "运动水平恢复"},
    },
    "ACL重建": {
        "急性期":    {"rom": 90,  "lsi": 40, "gait_speed": 0.6, "cadence": 88,
                     "desc": "保护移植物、消肿、被动ROM训练"},
        "亚急性期":  {"rom": 130, "lsi": 60, "gait_speed": 0.9, "cadence": 105,
                     "desc": "神经肌肉训练、本体感觉训练"},
        "功能恢复期":{"rom": 140, "lsi": 75, "gait_speed": 1.2, "cadence": 112,
                     "desc": "肌力强化（屈伸比≥0.7）、慢跑训练"},
        "功能强化期":{"rom": 145, "lsi": 90, "gait_speed": 1.4, "cadence": 118,
                     "desc": "运动专项训练、重返运动测试(LSI≥90%)"},
    },
    "PCL重建术": {
        "急性期":    {"rom": 70,  "lsi": 40, "gait_speed": 0.5, "cadence": 82,
                     "desc": "控制胫骨后移、被动屈膝"},
        "亚急性期":  {"rom": 110, "lsi": 60, "gait_speed": 0.8, "cadence": 100,
                     "desc": "强化股四头肌、限制腘绳肌主动收缩"},
        "功能恢复期":{"rom": 130, "lsi": 75, "gait_speed": 1.1, "cadence": 108,
                     "desc": "综合肌力训练、全ROM"},
        "功能强化期":{"rom": 140, "lsi": 88, "gait_speed": 1.3, "cadence": 115,
                     "desc": "运动专项训练"},
    },
    "半月板修复术": {
        "急性期":    {"rom": 60,  "lsi": 40, "gait_speed": 0.5, "cadence": 80,
                     "desc": "保护修复组织、限制负重与屈曲"},
        "亚急性期":  {"rom": 100, "lsi": 55, "gait_speed": 0.7, "cadence": 95,
                     "desc": "逐步增加ROM、低冲击训练"},
        "功能恢复期":{"rom": 120, "lsi": 70, "gait_speed": 0.9, "cadence": 105,
                     "desc": "全ROM训练、功能性运动"},
        "功能强化期":{"rom": 135, "lsi": 85, "gait_speed": 1.2, "cadence": 112,
                     "desc": "全面功能恢复"},
    },
    "其他": {
        "急性期":    {"rom": 90,  "lsi": 50, "gait_speed": 0.5, "cadence": 85,
                     "desc": "急性期康复"},
        "亚急性期":  {"rom": 110, "lsi": 60, "gait_speed": 0.7, "cadence": 100,
                     "desc": "亚急性期康复"},
        "功能恢复期":{"rom": 120, "lsi": 75, "gait_speed": 0.9, "cadence": 108,
                     "desc": "功能恢复训练"},
        "功能强化期":{"rom": 130, "lsi": 85, "gait_speed": 1.1, "cadence": 112,
                     "desc": "功能强化训练"},
    },
}


# ══════════════════════════════════════════════════════════════
#  手术类型归一化（必须位于 BodySegmentParams 之前）
# ══════════════════════════════════════════════════════════════
def _normalize_surgery_type(raw: str) -> str:
    """将各种手术类型别名归一化为标准名称，确保力矩系数和H/Q目标正确匹配。"""
    if not raw:
        return "其他"
    s = raw.strip()
    for key in TORQUE_RATIO_EXT_BY_SURGERY:
        if s == key:
            return key
    if any(t in s for t in ["全膝", "TKA", "total knee"]):
        return "全膝置换(TKA)"
    if any(t in s for t in ["单髁", "UKA", "unicompartment"]):
        return "单髁置换(UKA)"
    if any(t in s for t in ["ACL", "前交叉", "前十字"]):
        return "ACL重建"
    if any(t in s for t in ["PCL", "后交叉", "后十字"]):
        return "PCL重建术"
    if any(t in s for t in ["半月板", "半月", "meniscus"]):
        return "半月板修复"
    return "其他"


# ══════════════════════════════════════════════════════════════
#  工具函数（保持不变）
# ══════════════════════════════════════════════════════════════
def _get_age_group(age: int) -> str:
    if age <= 40:   return "20-40"
    elif age <= 60: return "41-60"
    else:           return "61-80"


def get_post_op_stage(weeks_post_op: float) -> str:
    for name, info in POST_OP_STAGES.items():
        lo, hi = info["weeks"]
        if lo <= weeks_post_op < hi:
            return name
    return "功能强化期"


def get_normative_percentile(peak_ext_torque: float, gender: str,
                              age: int, body_weight: float) -> dict:
    age_group = _get_age_group(age)
    key = (gender, age_group)
    norms = NORMATIVE_TORQUE.get(key, {"mean": 2.50, "std": 0.50,
                                        "p25": 2.10, "p50": 2.50, "p75": 2.90})
    nm, ns = norms["mean"], norms["std"]
    spec = (peak_ext_torque / body_weight) if body_weight > 0 else 0.0
    z    = (spec - nm) / ns if ns > 0 else 0.0
    pct  = float(sp_norm.cdf(z) * 100)

    if pct >= 75:   interp = "优秀（≥P75）"
    elif pct >= 50: interp = "良好（P50-P75）"
    elif pct >= 25: interp = "一般（P25-P50）"
    else:           interp = "偏低（<P25），建议加强"

    return {
        "percentile":       round(pct, 1),
        "z_score":          round(z, 2),
        "spec_value":       round(spec, 3),
        "norm_mean":        nm,
        "norm_std":         ns,
        "norm_p25":         norms["p25"],
        "norm_p50":         norms["p50"],
        "norm_p75":         norms["p75"],
        "norm_interpretation": interp,
        "age_gender_key":   f"{gender},{age_group}岁",
    }


def get_gait_speed_percentile(gait_speed: float, gender: str, age: int) -> dict:
    key   = (gender, _get_age_group(age))
    norms = NORMATIVE_GAIT_SPEED.get(key, {"mean": 1.35, "std": 0.20})
    z     = (gait_speed - norms["mean"]) / norms["std"]
    pct   = float(sp_norm.cdf(z) * 100)

    # 步速临床分类: Perera 2006 (MCID 0.05-0.10m/s), AWGS 2019 (肌少症<0.8m/s)
    if gait_speed >= 1.2:
        flag = "✅ 社区步行良好（≥1.2 m/s）"
    elif gait_speed >= 0.9:
        flag = "🟡 室外步行基本满足（0.9-1.2 m/s）"
    elif gait_speed >= 0.6:
        flag = "🟠 室内步行尚可，社区受限（0.6-0.9 m/s）"
    else:
        flag = "🔴 步行功能明显受限（<0.6 m/s）"

    return {
        "percentile":     round(pct, 1),
        "norm_mean":      norms["mean"],
        "norm_std":       norms["std"],
        "clinical_flag":  flag,
    }


def calculate_lsi(affected_value: float, healthy_value: float) -> dict:
    if healthy_value <= 0:
        return {"lsi": 0.0, "interpretation": "健侧数据无效", "flag": "❓",
                "affected": affected_value, "healthy": healthy_value}

    lsi = min((affected_value / healthy_value) * 100.0, 200.0)

    # LSI阈值: Grindem 2016 (RTS≥90%), Cristiani 2020 (ACLR中期≥75%)
    if lsi >= 90:
        flag, interp = "✅", f"优秀（{lsi:.1f}%≥90%），功能对称性良好"
    elif lsi >= 75:
        flag, interp = "🟡", f"良好（{lsi:.1f}%，75-90%），接近对称"
    elif lsi >= 60:
        flag, interp = "🟠", f"一般（{lsi:.1f}%，60-75%），存在功能差异"
    else:
        flag, interp = "🔴", f"不足（{lsi:.1f}%<60%），患侧功能明显受限"

    return {
        "lsi":            round(lsi, 1),
        "affected":       round(affected_value, 2),
        "healthy":        round(healthy_value, 2),
        "interpretation": interp,
        "flag":           flag,
    }


# ══════════════════════════════════════════════════════════════
#  体段参数类
# ══════════════════════════════════════════════════════════════
class BodySegmentParams:
    SIGMA_QUAD_BASE    = 25.0   # N/cm² (Narici 1992, MRI: 250 kN/m²=25 N/cm²)
    SIGMA_HAM_BASE     = 22.0   # Narici 1992 + 腘绳肌羽状角修正
    SIGMA_GASTROC_BASE = 20.0   # Maganaris 2001: 比目鱼肌~15, 腓肠肌混合型≈20

    def __init__(self, patient: dict):
        bw     = patient.get('weight',  70)
        ht_cm  = patient.get('height',  170)
        ht     = ht_cm / 100.0
        age    = patient.get('age',     40)
        gender = patient.get('gender', '男')

        if 'weeks_post_op' in patient:
            weeks = float(patient['weeks_post_op'])
        else:
            weeks = float(patient.get('months_post_op', 0)) * 4.333

        self.surgery_type  = _normalize_surgery_type(patient.get('surgery_type', '其他'))
        self.weeks_post_op = weeks
        self.post_op_stage = get_post_op_stage(weeks)

        # BMI & 脂肪修正模型 (Knapik 1996, Deurenberg 1991)
        self.bmi = bw / (ht ** 2) if ht > 0 else 22.0
        self._estimate_adiposity(patient, age, gender)

        # 使用交互效应模型替代独立乘法修正
        self._corr_model = ExtendedCorrectionModel()
        corr = self._corr_model.compute_correction(age, gender, self.surgery_type, weeks)

        self.sigma_quad    = self.SIGMA_QUAD_BASE    * corr
        self.sigma_ham     = self.SIGMA_HAM_BASE     * corr
        self.sigma_gastroc = self.SIGMA_GASTROC_BASE * corr
        self.age_gender_corr = corr

        if patient.get('shank_length', 0) > 0:
            self.L_shank, self.src_shank = patient['shank_length'] / 100.0, "实测"
        else:
            self.L_shank, self.src_shank = ht * 0.246, "估算"

        if patient.get('thigh_length', 0) > 0:
            self.L_thigh, self.src_thigh = patient['thigh_length'] / 100.0, "实测"
        else:
            self.L_thigh, self.src_thigh = ht * 0.245, "估算"

        self.m_shank      = bw * SHANK_MASS_RATIO
        self.m_thigh      = bw * THIGH_MASS_RATIO
        self.L_com_shank  = self.L_shank * SHANK_COM_RATIO
        self.L_com_thigh  = self.L_thigh * THIGH_COM_RATIO
        self.I_shank      = self.m_shank * (self.L_shank * SHANK_RG_RATIO) ** 2
        self.I_thigh      = self.m_thigh * (self.L_thigh * THIGH_RG_RATIO) ** 2

        thigh_circum = patient.get('thigh_circum', 0)
        if thigh_circum > 0:
            # ── 去脂大腿ACSA模型 ──
            # 同心圆几何模型 (Knapik 1996): r_muscle = r_total - SAT, A = π×r²
            # 修正系数拆分 (Knapik 0.649 = 0.90_geom × 0.72_fat):
            #   0.90: 大腿截面椭圆度修正 (非正圆, AP/ML≈0.75 → A_ellipse/A_circle≈0.88-0.92)
            #   0.72: 单点皮褶低估全周脂肪 (≈25-30%低估)
            # 本代码用 BMI→MRI-SAT 估算已替代皮褶, 修正了脂肪低估 →
            #   仅需几何修正 ≈0.90 (Housh 1995, Oka 1994 MRI验证)
            GEOM_CORR = 0.90  # 椭圆几何修正 (替代 Knapik 0.649)
            r_total = thigh_circum / (2 * np.pi)  # cm
            r_muscle = max(0.1, r_total - self._thigh_sat_cm)
            acsa_muscle = np.pi * r_muscle ** 2  # cm²
            # 股四头肌/大腿CSA比: Oka 1994(n=17,~50%); Hioki 2020(n>40, young~54%/old~51%);
            #   综合取0.50(保守估计), 老年人或瘦弱患者实际比值可能偏低(~0.48)
            QUAD_RATIO = 0.50
            acsa_quad   = acsa_muscle * GEOM_CORR * QUAD_RATIO
            # ── ACSA_slice → PCSA → 力 → 等速力矩 ──
            # 文献校准 (vs Liu 2025: 2.39Nm/kg×70kg=167N·m):
            #   Balshaw 2021 (DOI:10.1249/MSS.0000000000002691): ACSA@65%femur→strength r=0.719
            #   Erskine 2009 (DOI:10.1007/s00421-009-1085-7): QF specific tension 30±5 N/cm²
            #   Tsaopoulos 2006 (DOI:10.1016/j.jbiomech.2005.04.025): 髌腱力矩臂@60°≈4.5cm
            # 旧系数: 0.45(pCSA)×0.45(mom_arm)×L_thigh→组合0.2025L→ACSA_slice→PCSA低估6.7×
            #   力矩臂高估4×, 两者部分抵消但净低估1.6× → 校准至Liu 2025
            PCSA_RATIO = 3.0       # ACSA_slice → 全肌PCSA (Balshaw 2021)
            MOMENT_ARM_Q = 0.045   # m, 髌腱@60°膝屈 (Tsaopoulos 2006)
            MOMENT_ARM_H = 0.030   # m, 腘绳肌腱@膝
            self.torq_max_quad = (acsa_quad * PCSA_RATIO
                                  * self.sigma_quad * MOMENT_ARM_Q)
            self.torq_max_ham  = (acsa_quad * (0.35/0.50) * PCSA_RATIO
                                  * self.sigma_ham * MOMENT_ARM_H)
            self.src_circum    = "实测(去脂修正)"
            self._fat_corrected = True
        else:
            self.torq_max_quad = bw * 3.5 * corr
            self.torq_max_ham  = bw * 2.5 * corr
            self.src_circum    = "估算"
            self._fat_corrected = False

        self.bw     = bw
        self.age    = age
        self.gender = gender
        self.height_cm = patient.get('height', 170)

        self.grf_peak_ratio = 1.2
        self.grf_curve_custom = None

    def _estimate_adiposity(self, patient: dict, age: int, gender: str):
        """估算体脂率和大腿皮下脂肪厚度，用于去脂ACSA修正。

        基于:
        - Deurenberg 1991 (DOI: 10.1079/bjn19910073): BMI→体脂%方程
        - Ludescher 2011 (DOI: 10.1111/j.1365-2265.2011.04132.x): BMI→大腿SAT MRI
        - Condrò 2025 (DOI: 10.1186/s12967-025-06159-1): 大腿SAT超声常模
        """
        # 1) 体脂率 (Deurenberg 1991, R²=0.79, SEE=4.1%)
        sex_code = 1 if gender == '男' else 0
        self._bf_pct = 1.20 * self.bmi + 0.23 * age - 10.8 * sex_code - 5.4
        self._bf_pct = max(3.0, min(55.0, self._bf_pct))  # 生理范围夹紧

        # 2) 大腿皮下脂肪厚度 (mm) — 基于BMI的分段回归
        # 来自 Ludescher 2011 MRI + Condrò 2025 超声数据汇总
        if gender == '男':
            self._thigh_sat_mm = 2.0 * (self.bmi - 18.0) + 6.0
        else:
            self._thigh_sat_mm = 2.5 * (self.bmi - 18.0) + 12.0
        self._thigh_sat_mm = max(1.0, min(50.0, self._thigh_sat_mm))
        self._thigh_sat_cm = self._thigh_sat_mm / 10.0

        # 3) 若提供了腰围，用腰围/身高比(WHtR)微调脂肪估算
        waist = patient.get('waist_circum', 0)
        if waist > 0 and self.bmi > 0:
            ht_cm = patient.get('height', 170)
            whtr = waist / ht_cm if ht_cm > 0 else 0
            # WHtR > 0.5 为中心性肥胖 (Browning 2010)
            if whtr > 0.5 and self._bf_pct < 30:
                self._bf_pct += (whtr - 0.5) * 20  # WHtR超标 → 体脂上调
                self._thigh_sat_mm *= 1.0 + (whtr - 0.5) * 0.5
                self._thigh_sat_cm = self._thigh_sat_mm / 10.0

    def get_stage_targets(self) -> dict:
        targets_by_type = STAGE_TARGETS.get(self.surgery_type)
        if targets_by_type is None:
            targets_by_type = STAGE_TARGETS["其他"]
        return targets_by_type.get(self.post_op_stage,
                                   targets_by_type.get("功能强化期", {}))

    def correction_factor(self) -> float:
        est = (self.bw / 100.0) * (170.0 / 100.0) * 0.246
        return self.L_shank / est if est > 0 else 1.0

    def summary(self) -> str:
        pct = (1 - self.age_gender_corr) * 100
        fat_info = ""
        if self._fat_corrected:
            fat_info = (f" BMI{self.bmi:.1f} BF{self._bf_pct:.0f}% "
                       f"SAT{self._thigh_sat_mm:.1f}mm")
        return (f"小腿{self.L_shank*100:.1f}cm({self.src_shank})  "
                f"大腿{self.L_thigh*100:.1f}cm({self.src_thigh})  "
                f"围度{self.src_circum}{fat_info}  修正↓{pct:.0f}%  "
                f"[{self.post_op_stage}]  "
                f"力矩上限：股四头{self.torq_max_quad:.0f}N·m  腘绳{self.torq_max_ham:.0f}N·m")


# ══════════════════════════════════════════════════════════════
#  COMTracker — 全身质心轨迹估算
# ══════════════════════════════════════════════════════════════
class COMTracker:
    """
    使用 Winter 2009 人体测量学参数从17个COCO关键点估算全身质心(COM)轨迹。

    体段质量比和质心位置引用自 Winter, D.A. (2009) "Biomechanics and Motor Control
    of Human Movement", 4th ed., Table 3.1 & 3.2.
    """
    # (关键点对, 质量比, 质心位置权重(远端比例))
    # 格式: (proximal_idx, distal_idx, mass_ratio, com_ratio_from_proximal)
    SEGMENTS = [
        # 躯干: 肩部中心 → 髋部中心
        (5, 11, 0.355, 0.500),   # 上躯干（肩→髋）
        (6, 12, 0.355, 0.500),   # 镜像（从右侧关键点）
        # 大腿
        (11, 13, 0.100, 0.433),  # 左大腿
        (12, 14, 0.100, 0.433),  # 右大腿
        # 小腿
        (13, 15, 0.0465, 0.433), # 左小腿
        (14, 16, 0.0465, 0.433), # 右小腿
        # 足: 踝 → 踝下略（无足尖关键点，近似为踝关节位置偏移）
        (15, 15, 0.0145, 0.500), # 左足（近似用踝关节位置）
        (16, 16, 0.0145, 0.500), # 右足
        # 上臂
        (5, 7, 0.028, 0.436),    # 左上臂
        (6, 8, 0.028, 0.436),    # 右上臂
        # 前臂
        (7, 9, 0.016, 0.430),    # 左前臂
        (8, 10, 0.016, 0.430),   # 右前臂
        # 头部: 近似为鼻子的位置
        (0, 0, 0.081, 1.000),    # 头部（用鼻子关键点）
    ]

    def __init__(self, body_weight_kg: float = 70.0, height_m: float = 1.70):
        self.bw = body_weight_kg
        self.ht = height_m
        self._last_com = None

    def reset(self):
        """重置帧间状态。"""
        self._last_com = None

    def compute_com(self, keypoints: np.ndarray, pixel_scale: float = 1.0) -> np.ndarray:
        """
        从单帧关键点计算质心位置。

        参数:
            keypoints: shape (N, 2) 关键点数组 (像素坐标)
            pixel_scale: 米/像素 缩放因子

        返回:
            com: shape (2,) 质心位置 (米)
        """
        if keypoints is None or len(keypoints) < 17:
            return self._last_com if self._last_com is not None else np.zeros(2)

        com_sum = np.zeros(2, dtype=np.float64)
        total_mass = 0.0

        for prox, dist, mass_ratio, com_ratio in self.SEGMENTS:
            p_start = keypoints[prox]
            p_end = keypoints[dist]

            if p_start[0] <= 0 or p_start[1] <= 0:
                continue
            if p_end[0] <= 0 or p_end[1] <= 0:
                continue

            # 体段质心 = proximal + ratio * (distal - proximal)
            seg_com = p_start + com_ratio * (p_end - p_start)
            com_sum += mass_ratio * seg_com
            total_mass += mass_ratio

        if total_mass > 0:
            com = (com_sum / total_mass) * pixel_scale
        else:
            com = self._last_com if self._last_com is not None else np.zeros(2)

        self._last_com = com
        return com

    def compute_com_trajectory(self, keypoints_sequence: list,
                                 pixel_scales: list = None) -> np.ndarray:
        """
        计算时间序列质心轨迹。

        参数:
            keypoints_sequence: [np.ndarray(N,2)] 每帧的关键点
            pixel_scales: [float] 每帧的米/像素缩放，默认从身高估算

        返回:
            com_trajectory: shape (n_frames, 2) 质心轨迹 (米)
        """
        n = len(keypoints_sequence)
        if n == 0:
            return np.zeros((0, 2))

        coms = np.zeros((n, 2), dtype=np.float64)
        for i, kp in enumerate(keypoints_sequence):
            ps = pixel_scales[i] if pixel_scales and i < len(pixel_scales) else self._estimate_scale(kp)
            coms[i] = self.compute_com(kp, ps)
        return coms

    def compute_com_acceleration(self, com_trajectory: np.ndarray,
                                  fps: float,
                                  window_sec: float = 0.15) -> np.ndarray:
        """
        通过 Savitzky-Golay 滤波和二阶微分计算质心加速度。

        参数:
            com_trajectory: shape (n_frames, 2) 质心轨迹
            fps: 帧率
            window_sec: 平滑窗口时间（秒）

        返回:
            com_acc: shape (n_frames, 2) 加速度 (m/s²)
        """
        n = len(com_trajectory)
        if n < 3:
            return np.zeros((n, 2))

        window = max(3, min(int(window_sec * fps), n))
        window = window if window % 2 == 1 else window + 1
        if window < 3 or window > n:
            return np.zeros((n, 2))

        try:
            dt = 1.0 / fps
            com_smooth = savgol_filter(com_trajectory, window_length=window, polyorder=3, axis=0)
            vel = np.gradient(com_smooth, dt, axis=0)
            acc = np.gradient(vel, dt, axis=0)
            return acc
        except Exception:
            return np.zeros((n, 2))

    def _estimate_scale(self, keypoints: np.ndarray) -> float:
        """从关键点估算像素-米比例。"""
        if keypoints is None or len(keypoints) < 17:
            return 0.005  # 默认：0.5cm/像素

        # 测量从脚踝到鼻子的像素高度
        nose = keypoints[0]
        if nose[0] > 0:
            # 取两侧踝关节的y坐标
            ankle_ys = []
            for idx in [15, 16]:
                if keypoints[idx, 0] > 0:
                    ankle_ys.append(keypoints[idx, 1])
            if ankle_ys:
                pixel_height = abs(np.mean(ankle_ys) - nose[1])
                if pixel_height > 20:
                    return self.ht / pixel_height  # 米/像素

        # 回退：使用大腿长度估算
        left_knee, right_knee = keypoints[13], keypoints[14]
        left_hip, right_hip = keypoints[11], keypoints[12]
        thigh_px = 0
        if left_hip[0] > 0 and left_knee[0] > 0:
            thigh_px = max(thigh_px, np.linalg.norm(left_hip - left_knee))
        if right_hip[0] > 0 and right_knee[0] > 0:
            thigh_px = max(thigh_px, np.linalg.norm(right_hip - right_knee))
        if thigh_px > 10:
            return (self.ht * 0.245) / thigh_px  # 大腿约占身高24.5%

        return 0.005

    def estimate_pixel_scales(self, keypoints_sequence: list) -> list:
        """从关键点序列估算每帧的像素-米比例。"""
        return [self._estimate_scale(kp) for kp in keypoints_sequence]


# ══════════════════════════════════════════════════════════════
#  ExtendedCorrectionModel — 年龄-性别-术式交互效应修正
# ══════════════════════════════════════════════════════════════
class ExtendedCorrectionModel:
    """
    将独立的乘法修正因子升级为三维交互曲面模型：
    - 年龄×性别: 从NORMATIVE_TORQUE插值
    - 术式×时间: 从STAGE_TARGETS提取恢复曲线
    - 综合修正: 3D样条插值替代分段线性
    """
    def __init__(self):
        self._build_surgery_trajectories()
        self._build_age_gender_norms()

    def _build_surgery_trajectories(self):
        """从STAGE_TARGETS构建各术式的期望修正因子"""
        self.surgery_trajs = {}
        for surgery, stages in STAGE_TARGETS.items():
            max_rom = stages.get("功能强化期", {}).get("rom", 130)
            traj = {}
            for stage, targets in stages.items():
                if max_rom > 0:
                    traj[stage] = targets["rom"] / max_rom
                else:
                    traj[stage] = 0.6
            self.surgery_trajs[surgery] = traj

    def _build_age_gender_norms(self):
        """从NORMATIVE_TORQUE提取年龄-性别基准"""
        self.age_gender_base = {}
        for (gend, age_grp), data in NORMATIVE_TORQUE.items():
            self.age_gender_base[(gend, age_grp)] = data["mean"]
        # 参考组：男性20-40的力矩体重比
        ref = self.age_gender_base.get(("男", "20-40"), 3.12)
        self.age_gender_ratio = {}
        for key, val in self.age_gender_base.items():
            self.age_gender_ratio[key] = val / ref if ref > 0 else 1.0

    def _get_age_group(self, age: int) -> str:
        if age <= 40: return "20-40"
        elif age <= 60: return "41-60"
        else: return "61-80"

    def compute_correction(self, age: int, gender: str,
                            surgery_type: str, weeks_post_op: float) -> float:
        """
        计算综合修正因子（替代旧的独立乘法修正）。

        返回: [0.3, 1.0] 范围内的修正因子
        """
        # 1) 性别-年龄基础效应
        age_grp = self._get_age_group(age)
        base = self.age_gender_ratio.get((gender, age_grp), 0.7)

        # 2) 术式-时间效应（surgery_type已在BodySegmentParams中归一化）
        stage = get_post_op_stage(weeks_post_op)
        surgery_key = surgery_type if surgery_type in self.surgery_trajs else "其他"

        traj = self.surgery_trajs.get(surgery_key, {})
        time_factor = traj.get(stage, 0.7)

        # 3) 交互项：年龄×性别（绝经后女性的肌力衰减加速）
        interaction = 1.0
        if gender == "女" and age > 55:
            interaction *= 0.85  # 绝经后额外衰减
        if gender == "男" and age > 60:
            interaction *= 0.90  # 男性老年性肌少症

        # 4) 合成
        corr = base * time_factor * interaction
        return float(np.clip(corr, 0.3, 1.0))


# ══════════════════════════════════════════════════════════════
#  GRF估算器类（基于真实生物力学模型）
# ══════════════════════════════════════════════════════════════
class GRFEstimator:

    # peak ratios: Chao 1983 (10.1016/0021-9290(83)90129-X) — 正常1.04-1.20 BW
    # valley: 0.70-0.80 BW; shape_k: 经验双峰形态指数(无直接文献)
    GRF_PARAMS = {
        "normal": {
            "peak1_ratio": 1.10,
            "valley_ratio": 0.70,
            "peak2_ratio": 1.08,
            "shape_k": 2.5,   # 经验值: 模拟正常双峰GRF波形
        },
        "early_postop": {
            "peak1_ratio": 0.85,
            "valley_ratio": 0.65,
            "peak2_ratio": 0.75,
            "shape_k": 1.8,
        },
        "mid_postop": {
            "peak1_ratio": 0.95,
            "valley_ratio": 0.68,
            "peak2_ratio": 0.88,
            "shape_k": 2.0,
        },
        "late_postop": {
            "peak1_ratio": 1.05,
            "valley_ratio": 0.70,
            "peak2_ratio": 1.02,
            "shape_k": 2.3,
        },
        "fast_walk": {
            "peak1_ratio": 1.30,
            "valley_ratio": 0.65,
            "peak2_ratio": 1.35,
            "shape_k": 3.0,
        },
        "slow_walk": {
            "peak1_ratio": 0.90,
            "valley_ratio": 0.72,
            "peak2_ratio": 0.85,
            "shape_k": 2.0,
        }
    }

    def __init__(self, body_weight_kg: float, weeks_post_op: float = None,
                 com_tracker: Optional[COMTracker] = None):
        self.body_weight_N = body_weight_kg * GRAVITY
        self.body_weight_kg = body_weight_kg
        self.weeks_post_op = weeks_post_op
        self.com_tracker = com_tracker
        self._select_grf_model()
        self._last_com_acc = None

    def _select_grf_model(self):
        if self.weeks_post_op is None:
            self.current_model = "normal"
            self.model_params = self.GRF_PARAMS["normal"]
        elif self.weeks_post_op < 12:
            self.current_model = "early_postop"
            self.model_params = self.GRF_PARAMS["early_postop"]
        elif self.weeks_post_op < 24:
            self.current_model = "mid_postop"
            self.model_params = self.GRF_PARAMS["mid_postop"]
        else:
            self.current_model = "late_postop"
            self.model_params = self.GRF_PARAMS["late_postop"]

    def update_model_by_gait_speed(self, gait_speed_ms: float):
        if gait_speed_ms >= 1.5:
            self.current_model = "fast_walk"
            self.model_params = self.GRF_PARAMS["fast_walk"]
        elif gait_speed_ms < 0.8:
            self.current_model = "slow_walk"
            self.model_params = self.GRF_PARAMS["slow_walk"]

    def estimate_vertical_grf_v2(self,
                                  time: np.ndarray,
                                  angle_rad: np.ndarray,
                                  phase_labels: list = None,
                                  heel_strike_frames: list = None,
                                  toe_off_frames: list = None) -> np.ndarray:
        n = len(time)
        grf = np.zeros(n)

        if heel_strike_frames and len(heel_strike_frames) >= 2:
            return self._estimate_by_gait_cycles(time, grf, heel_strike_frames, toe_off_frames)

        if phase_labels and len(phase_labels) == n:
            return self._estimate_by_phases(time, grf, phase_labels, angle_rad)

        return self._estimate_simplified(grf, angle_rad)

    def _estimate_by_gait_cycles(self, time, grf, heel_strikes, toe_offs):
        n = len(time)
        for i in range(len(heel_strikes) - 1):
            hs = heel_strikes[i]
            hs_next = heel_strikes[i + 1]

            to = None
            for to_idx in toe_offs:
                if hs < to_idx < hs_next:
                    to = to_idx
                    break

            if to is None:
                continue

            cycle_len = hs_next - hs
            stance_len = to - hs
            swing_len = hs_next - to
            params = self.model_params

            for j in range(hs, min(hs_next, n)):
                if j <= to:
                    stance_pos = (j - hs) / stance_len if stance_len > 0 else 0
                    peak1 = params["peak1_ratio"] * np.exp(-((stance_pos - 0.1) ** 2) / (2 * 0.08 ** 2))
                    peak2 = params["peak2_ratio"] * np.exp(-((stance_pos - 0.55) ** 2) / (2 * 0.08 ** 2))
                    valley = params["valley_ratio"] * np.exp(-((stance_pos - 0.35) ** 2) / (2 * 0.10 ** 2))
                    grf[j] = np.maximum(peak1, valley)
                    grf[j] = np.maximum(grf[j], peak2)
                else:
                    swing_pos = (j - to) / swing_len if swing_len > 0 else 1
                    grf[j] = 0.1 * (1 - swing_pos)

            grf[hs:hs_next] = grf[hs:hs_next] * self.body_weight_N

        return np.clip(grf, self.body_weight_N * 0.05, self.body_weight_N * 2.5)

    def _estimate_by_phases(self, time, grf, phase_labels, angle_rad):
        n = len(grf)
        params = self.model_params

        for i in range(n):
            phase = phase_labels[i] if i < len(phase_labels) else "swing"
            angle = angle_rad[i] if i < len(angle_rad) else 0

            if phase in ["heel_strike", "heel strike"]:
                grf[i] = params["peak1_ratio"] * self.body_weight_N
            elif phase == "stance":
                grf[i] = params["valley_ratio"] * self.body_weight_N
            elif phase == "toe_off":
                grf[i] = params["peak2_ratio"] * self.body_weight_N
            elif phase == "swing":
                grf[i] = self.body_weight_N * 0.1
            else:
                angle_factor = np.clip(np.abs(np.sin(angle)), 0.2, 1.0)
                grf[i] = self.body_weight_N * (0.6 + 0.4 * angle_factor)

        grf = self._smooth_grf(grf)
        return np.clip(grf, self.body_weight_N * 0.05, self.body_weight_N * 2.5)

    def _estimate_simplified(self, grf, angle_rad):
        n = len(grf)
        params = self.model_params

        for i in range(n):
            cycle_pos = (i % 100) / 100
            grf[i] = self.body_weight_N * (0.7 + 0.4 * np.sin(2 * np.pi * cycle_pos))
            grf[i] = grf[i] * params["peak1_ratio"]

        return np.clip(grf, self.body_weight_N * 0.05, self.body_weight_N * 2.5)

    def _smooth_grf(self, signal: np.ndarray, window_sec: float = 0.05) -> np.ndarray:
        from scipy.signal import savgol_filter
        n = len(signal)
        window = max(5, min(int(window_sec * 30), n if n % 2 == 1 else n-1))
        window = window if window % 2 == 1 else window + 1
        if window >= 5 and n >= window:
            return savgol_filter(signal, window_length=window, polyorder=3)
        return signal

    def estimate_peak_grf(self, gait_speed_ms: float, cadence: float = None) -> float:
        if self.weeks_post_op is not None:
            if self.weeks_post_op < 12:
                base_ratio = 0.85
            elif self.weeks_post_op < 24:
                base_ratio = 0.95
            else:
                base_ratio = 1.05
        else:
            base_ratio = 1.05

        speed_factor = min(1.5, max(0.8, gait_speed_ms / 1.2))

        if cadence is not None:
            cadence_factor = min(1.2, max(0.9, cadence / 110))
        else:
            cadence_factor = 1.0

        peak_ratio = base_ratio * speed_factor * cadence_factor
        peak_ratio = np.clip(peak_ratio, 0.7, 1.8)

        return peak_ratio * self.body_weight_N

    # ── COM-based GRF methods ──────────────────────────────────────
    def estimate_from_com(self, com_trajectory, fps):
        if com_trajectory is None or len(com_trajectory) < 3:
            return np.array([])
        if self.com_tracker is None:
            self.com_tracker = COMTracker(self.body_weight_kg)
        acc = self.com_tracker.compute_com_acceleration(com_trajectory, fps)
        if len(acc) != len(com_trajectory):
            return np.array([])
        a_v = acc[:, 1]
        grf_v = self.body_weight_kg * (a_v + GRAVITY)
        return np.clip(grf_v, self.body_weight_N * 0.05, self.body_weight_N * 2.5)

    def estimate_grf_hybrid(self, time, angle_rad, com_trajectory, fps,
                              phase_labels=None, heel_strike_frames=None, toe_off_frames=None):
        n = len(time)
        grf_com = self.estimate_from_com(com_trajectory, fps)
        if len(grf_com) != n:
            return self.estimate_vertical_grf_v2(
                time, angle_rad, phase_labels, heel_strike_frames, toe_off_frames)
        grf = grf_com.copy()
        hs_list = heel_strike_frames
        to_list = toe_off_frames
        if (hs_list is None or to_list is None) and self.com_tracker is not None:
            try:
                acc = self.com_tracker.compute_com_acceleration(com_trajectory, fps)
                a_v = acc[:, 1]
                from scipy.signal import find_peaks
                if hs_list is None:
                    h, _ = find_peaks(a_v, distance=int(fps * 0.4), prominence=0.5 * GRAVITY)
                    hs_list = h.tolist()
                if to_list is None:
                    t, _ = find_peaks(-a_v, distance=int(fps * 0.4), prominence=0.5 * GRAVITY)
                    to_list = t.tolist()
            except Exception:
                pass
        if hs_list:
            params = self.model_params
            for hs in hs_list:
                if 0 <= hs < n:
                    impact = (params["peak1_ratio"] - 0.9) * self.body_weight_N
                    for j in range(max(0, hs - 1), min(n, hs + 3)):
                        if j < n:
                            grf[j] = max(grf[j], grf[j] + impact * 0.3)
        if phase_labels and len(phase_labels) == n:
            for i in range(n):
                p = phase_labels[i] if isinstance(phase_labels[i], str) else ""
                if p in ("swing", "toe_off"):
                    grf[i] = min(grf[i], self.body_weight_N * 0.15)
                elif p in ("heel_strike", "heel strike"):
                    grf[i] = max(grf[i], self.body_weight_N * 0.6)
        try:
            from scipy.signal import savgol_filter
            wl = min(7, n if n % 2 == 1 else n - 1)
            wl = max(3, wl)
            if wl >= 3 and n >= wl:
                grf = savgol_filter(grf, window_length=wl, polyorder=2)
        except Exception:
            pass
        return np.clip(grf, self.body_weight_N * 0.05, self.body_weight_N * 2.5)

    # 正常GRF峰值 1.04-1.20 BW (Chao 1983), 病理步态<0.85 BW = 明显异常
    def get_clinical_interpretation(self, grf_peak_ratio: float) -> dict:
        if grf_peak_ratio >= 1.2:
            interpretation = "GRF峰值正常偏大，下肢承重能力良好"
            level = "normal_high"
            color = "#22c55e"
        elif grf_peak_ratio >= 1.0:
            interpretation = "GRF峰值正常，下肢承重能力可"
            level = "normal"
            color = "#22c55e"
        elif grf_peak_ratio >= 0.85:
            interpretation = "GRF峰值轻度降低，可能存在保护性步态或肌力不足"
            level = "mild"
            color = "#eab308"
        elif grf_peak_ratio >= 0.7:
            interpretation = "GRF峰值中度降低，提示患侧避痛或肌力明显不足"
            level = "moderate"
            color = "#f97316"
        else:
            interpretation = "GRF峰值严重降低，步行功能受限明显"
            level = "severe"
            color = "#ef4444"

        return {
            "peak_ratio": round(grf_peak_ratio, 2),
            "peak_Newtons": round(grf_peak_ratio * self.body_weight_N, 0),
            "interpretation": interpretation,
            "level": level,
            "color": color,
        }


# ══════════════════════════════════════════════════════════════
#  COP Estimator — 基于足部关键点的压力中心估算
# ══════════════════════════════════════════════════════════════
class COPEstimator:
    """基于 MediaPipe 足部关键点（足跟、足尖、踝）估算矢状面压力中心轨迹。

    生物力学原理：
    - 支撑相期间 COP 从足跟→中足→足尖平滑移动
    - COP 到膝关节中心的矢状面距离决定了 GRF 力臂
    - KFM ≈ GRF_vertical × d(COP_x → knee_x)

    MediaPipe 33关键点提供：
    - 足跟 (29/30)、足尖 (31/32)、踝 (27/28)
    """

    def __init__(self, pixel_scale=0.005):
        self.pixel_scale = pixel_scale  # 米/像素
        self._cop_history = []

    def reset(self):
        """重置内部状态，确保多次 process() 调用间无交叉污染。"""
        self._cop_history.clear()

    def estimate_cop(self, foot_keypoints: dict, is_right_side: bool = True) -> dict:
        """
        从足部关键点估算单帧 COP 位置。

        参数:
            foot_keypoints: {"left_heel":(x,y), "right_heel":(x,y),
                             "left_toe":(x,y), "right_toe":(x,y),
                             "left_ankle":(x,y), "right_ankle":(x,y)}
            is_right_side: True=右侧患肢, False=左侧患肢

        返回:
            {"cop": np.array([x,y]) 像素坐标,
             "foot_axis": float 足部轴线方向(rad),
             "foot_length_px": float 足长(像素),
             "valid": bool}
        """
        side = "right" if is_right_side else "left"
        heel = foot_keypoints.get(f"{side}_heel", np.zeros(2))
        toe = foot_keypoints.get(f"{side}_toe", np.zeros(2))
        ankle = foot_keypoints.get(f"{side}_ankle", np.zeros(2))

        if np.all(heel == 0) or np.all(toe == 0) or np.all(ankle == 0):
            return {"valid": False, "cop": np.zeros(2),
                    "foot_axis": 0.0, "foot_length_px": 0.0}

        foot_vec = toe - heel
        foot_length = float(np.linalg.norm(foot_vec))
        if foot_length < 5:  # 足部太小，无效
            return {"valid": False, "cop": np.zeros(2),
                    "foot_axis": 0.0, "foot_length_px": 0.0}

        foot_axis = float(np.arctan2(foot_vec[1], foot_vec[0]))

        # COP 默认在足中部（后续可结合步态相位调整）
        cop = heel + foot_vec * 0.5

        self._cop_history.append(cop)
        if len(self._cop_history) > 60:
            self._cop_history.pop(0)

        return {
            "valid": True,
            "cop": cop,
            "foot_axis": foot_axis,
            "foot_length_px": foot_length,
            "heel": heel,
            "toe": toe,
            "ankle": ankle,
        }

    def estimate_cop_by_phase(self, foot_keypoints: dict, gait_phase: str,
                               is_right_side: bool = True) -> dict:
        """结合步态相位估算 COP 位置。

        支撑相 COP 轨迹（从足跟到足尖的百分比）：
        - heel_strike (0-10%):    COP @ 0-15% 足长
        - foot_flat   (10-30%):   COP @ 15-45% 足长
        - mid_stance  (30-50%):   COP @ 45-55% 足长
        - heel_off    (50-60%):   COP @ 55-85% 足长
        - toe_off     (60-62%):   COP @ 85-100% 足长
        - swing        (>62%):     COP 无效（无地面接触）
        """
        base = self.estimate_cop(foot_keypoints, is_right_side)
        if not base["valid"]:
            return base

        # COP 位置百分比映射
        cop_ratio_map = {
            "heel_strike": (0.05, 0.05),    # (~5%, ±5%)
            "foot_flat":   (0.25, 0.10),    # (~25%, ±10%)
            "mid_stance":  (0.50, 0.08),    # (~50%, ±8%)
            "heel_off":    (0.72, 0.10),    # (~72%, ±10%)
            "toe_off":     (0.92, 0.05),    # (~92%, ±5%)
        }

        phase_info = cop_ratio_map.get(gait_phase, (0.50, 0.15))
        cop_ratio = phase_info[0]

        heel = base["heel"]
        toe = base["toe"]
        foot_vec = toe - heel
        cop_phase = heel + foot_vec * cop_ratio

        base["cop"] = cop_phase
        base["cop_ratio"] = cop_ratio
        return base

    def estimate_cop_sequence(self, foot_keypoints_sequence: list,
                               phase_labels: list = None,
                               is_right_side: bool = True) -> np.ndarray:
        """计算整个序列的 COP 轨迹。

        返回:
            cop_trajectory: (n_frames, 2) COP 像素坐标
        """
        n = len(foot_keypoints_sequence)
        cops = np.zeros((n, 2), dtype=np.float32)

        for i, fk in enumerate(foot_keypoints_sequence):
            if fk is None:
                if i > 0:
                    cops[i] = cops[i - 1]
                continue

            if phase_labels and i < len(phase_labels):
                phase = phase_labels[i]
                if phase in ("swing", "toe_off"):
                    # 摆动相 COP 在趾端逐渐消失
                    if i > 0:
                        cops[i] = cops[i - 1] * 0.5
                    continue
                result = self.estimate_cop_by_phase(fk, phase, is_right_side)
            else:
                result = self.estimate_cop(fk, is_right_side)

            if result["valid"]:
                cops[i] = result["cop"]
            elif i > 0:
                cops[i] = cops[i - 1]

        return cops

    def compute_cop_knee_moment_arm(self, cop_positions: np.ndarray,
                                      knee_positions: np.ndarray,
                                      pixel_scale: float = None) -> np.ndarray:
        """计算 COP 到膝关节的矢状面力臂。

        参数:
            cop_positions: (n_frames, 2) COP 位置
            knee_positions: (n_frames, 2) 膝关节位置
            pixel_scale: 米/像素，默认使用初始化值

        返回:
            moment_arm: (n_frames,) 矢状面力臂 (米)
        """
        scale = pixel_scale if pixel_scale is not None else self.pixel_scale
        n = min(len(cop_positions), len(knee_positions))
        arm = np.zeros(n)
        for i in range(n):
            dx = cop_positions[i, 0] - knee_positions[i, 0]
            arm[i] = abs(dx) * scale
        return arm

    @property
    def median_cop(self) -> np.ndarray:
        if self._cop_history:
            return np.median(self._cop_history, axis=0)
        return np.zeros(2)

    def reset(self):
        self._cop_history.clear()


# ══════════════════════════════════════════════════════════════
#  生物力学引擎（改进版：加入GRF估算 + COP力臂修正）
# ══════════════════════════════════════════════════════════════
class BiomechEngine:
    def __init__(self, seg: BodySegmentParams, position: str = "站立",
                 correction_model = None):
        self.seg = seg
        self.position = position
        self.grf_estimator = GRFEstimator(seg.bw, weeks_post_op=seg.weeks_post_op)
        self.cop_estimator = COPEstimator()
        self._com_tracker = COMTracker(seg.bw, seg.height_cm / 100.0)
        self.use_grf_correction = True
        self.use_cop_correction = True
        # ML 力矩校正模型 (见 experiments/references/06_Mundt2020.md)
        # 从运动学特征学习纯物理模型残差，补偿 GRF 方向缺失导致的屈肌力矩低估
        self._correction_model = None
        self._correction_feature_names = None
        if correction_model is not None:
            self.load_correction_model(correction_model)

    def load_correction_model(self, model_source):
        """加载 GBM 残差校正模型。

        文献依据: [6] Mundt 2020 (DOI: 10.1016/j.jbiomech.2020.109860)
                  [7] Kanko 2021 (DOI: 10.1016/j.jbiomech.2021.110314)

        Args:
            model_source: 模型路径(.pkl) 或已加载的 dict/sklearn 模型
        """
        import pickle
        if isinstance(model_source, (str, Path)):
            path = Path(model_source)
            if not path.exists():
                raise FileNotFoundError(f"校正模型未找到: {path}")
            with open(path, "rb") as f:
                data = pickle.load(f)
        elif isinstance(model_source, dict):
            data = model_source
        else:
            # 直接传入 sklearn 模型
            self._correction_model = model_source
            self._correction_feature_names = None
            return

        if isinstance(data, dict):
            self._correction_model = data.get("model", data)
            self._correction_feature_names = data.get("feature_names", None)
        else:
            self._correction_model = data
            self._correction_feature_names = None

    def process(self, angles_deg: list, fps: float,
                frame_phases: list = None,
                gait_speed_ms: float = None,
                cadence_steps_per_min: float = None,
                keypoints_sequence: list = None,
                pixel_scales: list = None,
                foot_keypoints_sequence: list = None,
                keypoints_33_sequence: list = None,
                hip_angles_deg: list = None,
                ankle_angles_deg: list = None) -> dict:
        if len(angles_deg) < 6:
            return self._empty_result()

        # 重置有状态组件，防止多次调用间的交叉污染
        self.cop_estimator.reset()
        self._com_tracker.reset()

        seg = self.seg
        dt = 1.0 / fps
        ang = np.array(angles_deg, dtype=float)
        t = np.arange(len(ang)) * dt

        wl = max(5, min(11, len(ang) if len(ang) % 2 != 0 else len(ang) - 1))
        ang_s = savgol_filter(ang, window_length=wl, polyorder=3)

        omega_deg = np.gradient(ang_s, dt)
        alpha_deg = np.gradient(omega_deg, dt)
        omega_rad = np.radians(omega_deg)
        alpha_rad = np.radians(alpha_deg)

        theta_shank = np.radians(90.0 - ang_s)
        # 开放链经验简化: 大腿角≈60%膝关节角 (无直接文献, Eslamy 2021 ρ>0.95但非线性)
        theta_thigh = np.radians(ang_s * 0.6)
        gfac = 1.0 if self.position == "站立" else 0.15  # 仰卧位≈85%体重由支撑面承担

        # ⭐ 估算地面反作用力（GRF）── 优先级: Newtonian COM > 参数模板
        # 方法: GRF = m_body × (a_COM − g), Gard 2004 (10.1016/j.humov.2003.11.002)
        #        Patoz 2021 (10.1016/j.gaitpost.2021.07.013): RMSE≤0.17BW, <6.5%误差
        # 抗痛步态: Bi 2025 (10.1016/j.medengphy.2025.104309) TKA术后双峰减弱
        grf_vertical = None
        grf_peak_N = seg.bw * GRAVITY
        grf_interpretation = {"interpretation": "GRF估算未启用", "level": "unknown"}
        grf_method = "none"

        if self.use_grf_correction:
            if self.grf_estimator is None or self.grf_estimator.weeks_post_op != seg.weeks_post_op:
                self.grf_estimator = GRFEstimator(body_weight_kg=seg.bw, weeks_post_op=seg.weeks_post_op)

            # 方法1 (首选): Newtonian COM-based GRF — 从关键点运动学反推
            if keypoints_sequence and len(keypoints_sequence) == len(ang_s):
                com_traj = self._com_tracker.compute_com_trajectory(keypoints_sequence, pixel_scales)
                grf_newtonian = self.grf_estimator.estimate_from_com(com_traj, fps)
                if len(grf_newtonian) == len(ang_s):
                    grf_vertical = grf_newtonian
                    grf_method = "newtonian_com"  # Newton第二定律, Gard 2004验证
                else:
                    # Newtonian计算失败 → 退回到混合方法
                    grf_vertical = self.grf_estimator.estimate_grf_hybrid(
                        time=t, angle_rad=np.radians(ang_s),
                        com_trajectory=com_traj, fps=fps,
                        phase_labels=frame_phases,
                        heel_strike_frames=None, toe_off_frames=None
                    )
                    grf_method = "hybrid"

            # 方法2 (回退): 参数化模板 — 无关键点或Newtonian失败时使用
            if grf_vertical is None or len(grf_vertical) != len(ang_s):
                if gait_speed_ms is not None and gait_speed_ms > 0:
                    self.grf_estimator.update_model_by_gait_speed(gait_speed_ms)
                grf_vertical = self.grf_estimator.estimate_vertical_grf_v2(
                    time=t, angle_rad=np.radians(ang_s),
                    phase_labels=frame_phases,
                    heel_strike_frames=None, toe_off_frames=None
                )
                grf_method = "template"

            # 抗痛步态修正 (TKA术后/慢步速 — 双峰减弱)
            if (grf_vertical is not None and len(grf_vertical) > 0
                    and (seg.weeks_post_op is not None and seg.weeks_post_op < 12
                         or (gait_speed_ms is not None and gait_speed_ms < 0.8))):
                # Bi 2025: TKA术后vGRF双峰显著减弱, 峰值降低约15-25%
                antalgic_factor = 0.80 if (seg.weeks_post_op and seg.weeks_post_op < 12) else 0.88
                grf_vertical = grf_vertical * antalgic_factor + (
                    seg.bw * GRAVITY * (1 - antalgic_factor) * 0.5)
                grf_method += "+antalgic"

            if grf_vertical is not None and len(grf_vertical) > 0:
                grf_peak_N = np.max(grf_vertical)
                grf_peak_ratio = grf_peak_N / (seg.bw * GRAVITY) if seg.bw > 0 else 0
                grf_interpretation = self.grf_estimator.get_clinical_interpretation(grf_peak_ratio)
            else:
                grf_peak_N = self.grf_estimator.estimate_peak_grf(
                    gait_speed_ms=gait_speed_ms or 1.0,
                    cadence=cadence_steps_per_min
                )
                grf_peak_ratio = grf_peak_N / (seg.bw * GRAVITY) if seg.bw > 0 else 0
                grf_interpretation = self.grf_estimator.get_clinical_interpretation(grf_peak_ratio)

        # 惯性项
        M_shank_i = seg.I_shank * alpha_rad
        M_thigh_i = seg.I_thigh * alpha_rad * 0.168  # 0.168 = 0.6 (thigh-angle mapping) x 0.28 (empirical)

        # 重力项
        M_shank_g = (seg.m_shank * GRAVITY * seg.L_com_shank * np.cos(theta_shank) * gfac)
        M_thigh_g = (seg.m_thigh * GRAVITY * seg.L_com_thigh * np.cos(theta_thigh) * 0.30 * gfac)

        # GRF贡献项 — 优先使用 COP 力臂，退回到小腿长度估算
        M_grf = np.zeros_like(ang_s)
        cop_moment_arm_used = False
        cop_trajectory = None
        if grf_vertical is not None and len(grf_vertical) == len(ang_s):
            # 尝试使用足部关键点计算 COP 力臂
            if (self.use_cop_correction and foot_keypoints_sequence
                    and len(foot_keypoints_sequence) == len(ang_s)):
                try:
                    cop_trajectory = self.cop_estimator.estimate_cop_sequence(
                        foot_keypoints_sequence, frame_phases,
                        is_right_side=True
                    )
                    # 从关键点序列提取膝关节像素位置
                    knee_positions = np.zeros((len(ang_s), 2))
                    for i in range(len(ang_s)):
                        if keypoints_sequence and i < len(keypoints_sequence):
                            kp = keypoints_sequence[i]
                            if kp is not None and len(kp) >= 15:
                                knee_positions[i] = kp[14]  # COCO right knee
                        else:
                            knee_positions[i] = np.zeros(2)

                    # COP → 膝关节力臂（矢状面水平距离）
                    moment_arm_cop = self.cop_estimator.compute_cop_knee_moment_arm(
                        cop_trajectory, knee_positions,
                        pixel_scale=(pixel_scales[0] if pixel_scales else 0.005)
                    )

                    # 使用 COP 力臂计算 GRF 对膝关节的力矩
                    # moment_arm_cop 已包含正确符号（COP在膝前=伸肌+，在膝后=屈肌-）
                    M_grf_cop = grf_vertical * moment_arm_cop * 0.85
                    # 不允许 clip 到≥0，保留屈肌（负值）贡献
                    M_grf_cop = np.clip(M_grf_cop, -seg.torq_max_ham * 0.5, seg.torq_max_quad * 1.2)

                    # 平滑过渡：COP有效帧用COP力臂，无效帧退回到小腿长度估算
                    cop_valid_mask = np.array([
                        fk is not None and not np.all(fk.get("right_heel", [0, 0]) == 0)
                        if fk else False
                        for fk in foot_keypoints_sequence
                    ])

                    # 传统小腿长度力臂（含连续符号过渡）
                    # 见上文 [1][2][3] 参考文献
                    _ma = seg.L_shank * np.sin(np.radians(ang_s))
                    _a_norm = np.clip(ang_s / 15.0, 0.0, 1.0)
                    _v_dir = np.where(omega_deg >= 0, 1.0, -1.0)
                    M_grf_shank = grf_vertical * _ma * 0.5 * (_a_norm + (1.0 - _a_norm) * _v_dir)

                    # 混合：COP 有效帧用 COP，无效帧用小腿长度
                    M_grf = np.where(cop_valid_mask, M_grf_cop, M_grf_shank)
                    cop_moment_arm_used = np.any(cop_valid_mask)
                except Exception:
                    # COP 计算失败，退回到传统方法（含连续符号过渡）
                    # 见上文 [1][2][3] 参考文献
                    _ma = seg.L_shank * np.sin(np.radians(ang_s))
                    _a_norm = np.clip(ang_s / 15.0, 0.0, 1.0)
                    _v_dir = np.where(omega_deg >= 0, 1.0, -1.0)
                    M_grf = grf_vertical * _ma * 0.5 * (_a_norm + (1.0 - _a_norm) * _v_dir)
            else:
                # GRF 力臂大小（始终非负）
                moment_arm_mag = seg.L_shank * np.sin(np.radians(ang_s))

                # ── GRF 力矩符号估计 ──
                # 文献依据：正常步态中 GRF 对膝力矩的方向在支撑期内会发生转变
                #   支撑早期 — GRF 在膝后方 → 伸肌力矩（正值）
                #   支撑末期 — GRF 在膝前方 → 屈肌力矩（负值）
                # 参考:
                #   [1] Perry J, Burnfield JM. Gait Analysis: Normal and Pathological
                #       Function. 2nd ed. SLACK Incorporated; 2010. ISBN 978-1-55642-766-4.
                #       → 步态分期定义和各期膝力矩方向
                #   [2] Winter DA. Biomechanics and Motor Control of Human Movement.
                #       4th ed. John Wiley & Sons; 2009. DOI: 10.1002/9780470549148
                #       → Ch.7: GRF 对膝关节力臂从 +3cm(伸)转变为 -2cm(屈)
                #   [3] Chao EY, et al. Normative data of knee joint motion and ground
                #       reaction forces in adult level walking. J Biomech. 1983;
                #       16(2):109-121. DOI: 10.1016/0021-9290(83)90129-X
                #       → 正常步态 GRF 波形与膝力矩的关系
                #
                # 实现：连续过渡函数，无硬阈值
                #   膝角 > 15°  → 始终为伸肌（+1）
                #   膝角 = 0° 且伸展中 → 屈肌（-1），代表支撑末期
                #   膝角 = 0° 且屈曲中 → 伸肌（+1），代表足跟着地
                #   0-15° 之间：线性插值混合
                angle_norm = np.clip(ang_s / 15.0, 0.0, 1.0)
                vel_dir = np.where(omega_deg >= 0, 1.0, -1.0)
                grf_sign = angle_norm + (1.0 - angle_norm) * vel_dir

                M_grf = grf_vertical * moment_arm_mag * 0.5 * grf_sign

            # 允许负值（屈肌力矩），保留上限防止发散
            M_grf = np.clip(M_grf, -seg.torq_max_ham * 0.5, seg.torq_max_quad * 1.2)

        # 净力矩
        M_net = M_shank_i + M_shank_g + M_thigh_i + M_thigh_g + M_grf
        M_net = np.clip(M_net, -seg.torq_max_ham, seg.torq_max_quad)

        # ── ML 残差校正 ──
        # 用 GBM 从运动学特征学习纯物理模型的系统残差(主要是 GRF 方向缺失导致的
        # 屈肌力矩低估)。详见 experiments/references/06_Mundt2020.md 和
        # experiments/references/07_Kanko2021.md
        if self._correction_model is not None:
            hip = (np.array(hip_angles_deg) if hip_angles_deg is not None
                   else np.zeros_like(ang_s))
            ankle = (np.array(ankle_angles_deg) if ankle_angles_deg is not None
                     else np.zeros_like(ang_s))
            _min_c = min(len(ang_s), len(hip), len(ankle), len(M_net), len(grf_vertical))
            _ang_s = ang_s[:_min_c]
            _omega = omega_deg[:_min_c]
            _grf = np.array(grf_vertical[:_min_c] if len(grf_vertical) > 0 else np.zeros(_min_c)) * 0.01
            _feat = np.column_stack([
                _ang_s,
                np.sin(np.radians(_ang_s)),
                np.cos(np.radians(_ang_s)),
                _omega,
                np.abs(_omega),
                _omega * np.sign(_ang_s + 1e-6),
                alpha_deg[:_min_c],
                hip[:_min_c],
                ankle[:_min_c],
                _ang_s * _omega * 0.01,
                M_net[:_min_c],
                _grf,
                np.sign(_omega + 1e-6),                        # omega方向 (新)
                np.sin(2 * np.radians(_ang_s)),                 # sin(2*angle) (新)
                _omega / (1.0 + np.abs(_ang_s) / 30.0),         # vel_pos (新)
            ])
            _mask = ~np.isnan(_feat).any(axis=1)
            _feat = _feat[_mask]
            corr = np.zeros(len(ang_s))
            if len(_feat) > 0:
                _pred = self._correction_model.predict(_feat)
                _pred = np.clip(_pred, -seg.torq_max_ham * 0.5, seg.torq_max_quad * 0.5)
                corr[_mask[:len(corr)]] = _pred[:sum(_mask[:len(corr)])]
            M_net = M_net + corr[:len(M_net)]
            M_net = np.clip(M_net, -seg.torq_max_ham, seg.torq_max_quad)

        M_ext = np.where(M_net > 0, M_net, 0.0)
        M_flex = np.where(M_net < 0, -M_net, 0.0)

        power = M_net * omega_rad
        work_series = cumtrapz(np.abs(power), t, initial=0)

        rfd = float(np.max(np.gradient(M_ext, dt))) if M_ext.any() else 0.0
        rfd_norm = rfd / seg.bw if seg.bw > 0 else 0.0

        alpha_rms = float(np.sqrt(np.mean(alpha_rad ** 2)))
        smoothness_idx = max(0.0, 100.0 - min(100.0, alpha_rms * 180 / np.pi))

        peak_ext = float(np.max(M_ext)) if M_ext.any() else 0.0
        norm_d = get_normative_percentile(peak_ext, seg.gender, seg.age, seg.bw)

        phase_torques = {}
        if frame_phases and len(frame_phases) == len(M_ext):
            stance_mask = np.array([p in ("stance", "heel_strike") for p in frame_phases])
            swing_mask = np.array([p in ("swing", "toe_off") for p in frame_phases])
            if np.any(stance_mask):
                phase_torques["stance_peak_ext_torque"] = float(np.max(M_ext[stance_mask]))
                phase_torques["stance_mean_ext_torque"] = float(np.mean(M_ext[stance_mask]))
            if np.any(swing_mask):
                phase_torques["swing_peak_ext_torque"] = float(np.max(M_ext[swing_mask]))

        stage_targets = seg.get_stage_targets()

        result = {
            "t": t.tolist(),
            "angle_smooth": ang_s.tolist(),
            "omega_deg": omega_deg.tolist(),
            "alpha_deg": alpha_deg.tolist(),
            "torque_net": M_net.tolist(),
            "torque_ext": M_ext.tolist(),
            "torque_flex": M_flex.tolist(),
            "power": power.tolist(),
            "work_series": work_series.tolist(),

            "grf_vertical": grf_vertical.tolist() if grf_vertical is not None else [],
            "grf_peak_N": float(grf_peak_N),
            "grf_peak_BW_ratio": float(grf_peak_N / (seg.bw * GRAVITY)) if seg.bw > 0 else 0,
            "grf_interpretation": grf_interpretation,
            "grf_waveform_type": self.grf_estimator.current_model if self.grf_estimator else "unknown",
            "grf_method": grf_method,  # newtonian_com/hybrid/template+antalgic
            "use_grf_correction": self.use_grf_correction,
            "cop_moment_arm_used": cop_moment_arm_used,
            "cop_trajectory": cop_trajectory.tolist() if cop_trajectory is not None else [],

            "max_flexion": float(np.max(ang)),
            "max_extension": float(np.min(ang)),
            "rom": float(np.max(ang) - np.min(ang)),
            "peak_angular_vel": float(np.max(np.abs(omega_deg))),
            "mean_angular_vel": float(np.mean(np.abs(omega_deg))),
            "peak_angular_accel": float(np.max(np.abs(alpha_deg))),

            "peak_ext_torque": peak_ext,
            "peak_flex_torque": float(np.max(M_flex)) if M_flex.any() else 0.0,
            "mean_ext_torque": float(np.mean(M_ext)),

            "total_work": float(work_series[-1]),
            "peak_power": float(np.max(np.abs(power))),

            "rfd": rfd,
            "rfd_norm": rfd_norm,
            "smoothness_idx": smoothness_idx,

            "shank_length_used": seg.L_shank * 100,
            "thigh_length_used": seg.L_thigh * 100,
            "body_mass_corr": seg.correction_factor(),
            "seg_summary": seg.summary(),
            "torq_max_quad": seg.torq_max_quad,
            "torq_max_ham": seg.torq_max_ham,
            "fps": fps,
            "measure_position": self.position,

            "norm_percentile": norm_d["percentile"],
            "norm_mean": norm_d["norm_mean"],
            "norm_std": norm_d["norm_std"],
            "norm_p25": norm_d["norm_p25"],
            "norm_p50": norm_d["norm_p50"],
            "norm_p75": norm_d["norm_p75"],
            "norm_interpretation": norm_d["norm_interpretation"],
            "spec_torque": norm_d["spec_value"],
            "norm_age_gender": norm_d["age_gender_key"],

            "post_op_stage": seg.post_op_stage,
            "stage_targets": stage_targets,

            **phase_torques,
        }
        return result

    def calculate_dynamics(self, times, angles, mode="OKC", is_healthy_side=False):
        if not angles:
            return self._empty_result()
        fps = 1.0 / (times[1] - times[0]) if len(times) > 1 and times[1] != times[0] else 30.0
        return self.process(angles, fps)

    def _empty_result(self) -> dict:
        return {
            "peak_ext_torque": 0, "spec_torque": 0, "smoothness_idx": 0,
            "rom": 0, "max_flexion": 0, "peak_angular_vel": 0,
            "total_work": 0, "peak_power": 0, "rfd": 0, "rfd_norm": 0,
            "norm_percentile": 0, "norm_interpretation": "数据不足",
            "post_op_stage": "未知", "stage_targets": {},
            "grf_vertical": [], "grf_peak_N": 0, "grf_peak_BW_ratio": 0,
            "grf_interpretation": {"interpretation": "数据不足", "level": "unknown"},
            "grf_waveform_type": "unknown",
            "grf_method": "none",
            "use_grf_correction": False,
            "cop_moment_arm_used": False,
            "cop_trajectory": [],
            "t": [], "angle_smooth": [], "torque_ext": [],
            "torque_flex": [], "torque_net": [], "power": [], "work_series": [],
        }

    def export_to_opensim(self, times, angles, save_path):
        try:
            header = ["Coordinates_Export", "version=1",
                      f"nRows={len(times)}", "nColumns=2",
                      "inDegrees=yes", "endheader", "time\tknee_angle_r"]
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(header) + "\n")
                for tv, av in zip(times, angles):
                    f.write(f"{tv:.4f}\t{av:.4f}\n")
            return True
        except Exception as e:
            print(f"OpenSim导出失败: {e}")
            return False


# ══════════════════════════════════════════════════════════════
def _get_hq_target_for_surgery(surgery_type: str, age: int) -> float:
    """根据术式和年龄返回 H/Q 目标值（对照 HQ_NORM_BY_SURGERY_AGE）。"""
    stype = _normalize_surgery_type(surgery_type)
    norms = HQ_NORM_BY_SURGERY_AGE.get(stype)
    if norms is None:
        norms = HQ_NORM_BY_SURGERY_AGE.get("其他", {"<40": 0.60, "40-60": 0.58, ">60": 0.55})
    if age < 40:
        return norms.get("<40", 0.60)
    elif age <= 60:
        return norms.get("40-60", 0.58)
    else:
        return norms.get(">60", 0.55)


# ══════════════════════════════════════════════════════════════
#  肌力估算
# ══════════════════════════════════════════════════════════════
def estimate_muscle_strength(bio: dict, seg: BodySegmentParams,
                              hq_target: float = None,
                              calib: dict = None) -> dict:
    """
    估算各肌群肌力强度，自动应用手术类型特异性修正。

    流程：
    1. 从 seg.surgery_type 查找 TORQUE_RATIO_EXT/FLEX_BY_SURGERY
    2. 调整力矩预期最大值（torq_max_quad * ext_ratio）
    3. H/Q 目标自动按术式+年龄分层查找（hq_target=None 时）
    4. 应用个人校准系数（如 calib 已校准）

    calib: 个人校准系数 {'quad_factor': K_q, 'ham_factor': K_h, ...}
            来自等速仪实测/视频估算比值 K = iso_measured / video_estimated
    """
    rom = bio.get("rom", 0)
    ptorq = bio.get("peak_ext_torque", 0)
    pvel = bio.get("peak_angular_vel", 0)
    work = bio.get("total_work", 0)
    bw = seg.bw

    # 手术类型特异性力矩修正 (归一化手术名称 → 精确匹配)
    surgery_type = _normalize_surgery_type(seg.surgery_type)
    ext_ratio = TORQUE_RATIO_EXT_BY_SURGERY.get(surgery_type, 0.95)
    flex_ratio = TORQUE_RATIO_FLEX_BY_SURGERY.get(surgery_type, 0.95)

    # 手术类型调整后的最大力矩预期值
    # BW地板: 防止ACSA对瘦小患者过度低估→评分区分度丧失
    #   Liu 2025: 女61-80均值1.43, 男61-80均值1.78 Nm/kg → 地板取2.0(保守,低于正常值)
    tmax_quad = max(seg.torq_max_quad * ext_ratio,
                    bw * 2.0 * ext_ratio)
    tmax_ham = seg.torq_max_ham * flex_ratio

    # H/Q 目标值自动查找
    if hq_target is None:
        hq_target = _get_hq_target_for_surgery(surgery_type, seg.age)

    rom_s = min(100, rom / 130 * 100)   # 正常膝关节主动屈曲ROM≈130-135° (Brinlee 2022)
    torq_s = min(100, ptorq / tmax_quad * 100) if tmax_quad > 0 else min(100, ptorq / (bw*2.5) * 100)
    vel_s = min(100, pvel / 200 * 100)   # 200°/s ≈ 日常功能活动速度上限 (慢跑≈180°/s)
    work_s = min(100, work / (bw*3) * 100)  # bw*3: 经验值 ≈30次体重深蹲总功

    # ── 复合评分权重 ──
    # 权重基于临床生物力学原则 (力矩>ROM>速度>耐力):
    #   力矩 0.45: 力量是关节功能第一决定因素 (Ploutz-Snyder 2002)
    #   ROM  0.25: ROM是功能基础，但术后早期受限不影响预后 (Brinlee 2022)
    #   速度 0.20: 反映爆发力/功率输出
    #   做功 0.10: 耐力/能量指标，区分度有限
    # 文献依据: 当前权重为临床经验值，未经PCA或RCT验证。
    #   Haxton 1944 (DOI:10.1113/jphysiol.1944.sp004114): 腓肠肌力臂解剖测量 →
    #     支持腓肠肌在屈膝力矩中贡献约70%的膝屈曲力矩。
    #   Maganaris 2001 (DOI:10.1113/jphysiol.2001.012878): 比目鱼肌特异张力MRI测量 →
    #     跖屈肌群特异张力约20-25N/cm²，低于股四头肌(30N/cm²)，支持跖屈权重仅0.60。
    #   Cronin 2017 (DOI:10.2522/ptj.20160025): TKA术后腓肠肌恢复轨迹 →
    #     术后6个月腓肠肌力矩恢复至健侧65-75%，验证0.70经验系数在术后人群的合理性。
    # 待改进: 建议补充小样本临床验证队列 (n≥30) 校准 0.45/0.25/0.20/0.10 权重。
    comp = rom_s*0.25 + torq_s*0.45 + vel_s*0.20 + work_s*0.10

    # 个人校准系数
    k_quad = 1.0
    k_ham = 1.0
    k_gastroc = 1.0
    if calib and calib.get('calibrated'):
        k_quad = calib.get('quad_factor', 1.0)
        k_ham = calib.get('ham_factor', 1.0)
        k_gastroc = calib.get('gastroc_factor', 1.0)

    return {
        "quad": round(max(0, min(100, comp * 1.05 * k_quad)), 1),
        # H/Q归一化: 0.55=Liu 2025中国非运动员健康基线 (原0.65为运动员基线,已弃用)
        "ham": round(max(0, min(100, comp * hq_target/0.55 * k_ham)), 1),
        # 腓肠肌 ×0.70: Haxton 1944 腓肠肌力臂解剖数据支持该倍数;
        #   Cronin 2017 TKA术后6月健侧比65-75% 验证术后人群合理性
        "gastroc": round(max(0, min(100, comp * 0.70 * k_gastroc)), 1),
        # 跖屈肌 ×0.60: Maganaris 2001 比目鱼肌特异张力(20-25N/cm²)
        #   低于股四头肌(30N/cm²), 故跖屈倍率低于股四头肌(1.05)
        "plantar": round(max(0, min(100, comp * 0.60)), 1),
        "composite": round(comp, 1),
        "torq_max_used": round(tmax_quad, 1),
        "hq_target": round(hq_target * 100, 1),
        "ext_ratio_used": round(ext_ratio, 3),
        "flex_ratio_used": round(flex_ratio, 3),
        "surgery_type": surgery_type,
        "k_quad_calib": round(k_quad, 4),
        "k_ham_calib": round(k_ham, 4),
    }
