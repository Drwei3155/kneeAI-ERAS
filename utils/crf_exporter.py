"""CRF 数据自动导出 —— 将分析结果输出为可直接填入 CRF 表的格式。

用法:
    from utils.crf_exporter import export_crf_row
    export_crf_row(patient, result, biomech, gait, "CRF_001", "output.csv")
"""
import csv
import os
from datetime import datetime


def export_crf_row(patient: dict, analysis_result: dict, biomech: dict,
                   gait: dict, crf_id: str, output_csv: str = None):
    """将单例分析结果导出为 CRF 行。

    参数:
        patient: 患者信息字典
        analysis_result: 完整分析结果（来自 BilateralVideoThread）
        biomech: 生物力学计算结果
        gait: 步态分析结果
        crf_id: CRF 编号
        output_csv: 输出 CSV 路径，None 则追加到默认文件
    """
    if output_csv is None:
        output_csv = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "exports", "crf_data.csv"
        )

    # 提取 G 段字段
    row = _extract_crf_g_section(crf_id, patient, analysis_result, biomech, gait)

    # 写入 CSV
    file_exists = os.path.isfile(output_csv)
    with open(output_csv, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)

    print(f"[CRF] {crf_id} 已导出 → {output_csv}")
    return output_csv


def export_crf_batch(records: list, output_csv: str = None):
    """批量导出多条 CRF 记录。"""
    if output_csv is None:
        output_csv = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "exports", "crf_data.csv"
        )

    if not records:
        return

    file_exists = os.path.isfile(output_csv)
    with open(output_csv, "w", newline="", encoding="utf-8-sig") as f:
        first = _extract_crf_g_section(
            records[0]["crf_id"], records[0]["patient"],
            records[0].get("result", {}), records[0].get("biomech", {}),
            records[0].get("gait", {})
        )
        writer = csv.DictWriter(f, fieldnames=list(first.keys()))
        writer.writeheader()

        for rec in records:
            row = _extract_crf_g_section(
                rec["crf_id"], rec["patient"],
                rec.get("result", {}), rec.get("biomech", {}),
                rec.get("gait", {})
            )
            writer.writerow(row)

    print(f"[CRF] 批量导出 {len(records)} 条记录 → {output_csv}")
    return output_csv


def _extract_crf_g_section(crf_id: str, patient: dict, result: dict,
                            biomech: dict, gait: dict) -> dict:
    """从分析结果提取 CRF G 段（视频分析输出）数据。"""
    bw = patient.get("weight", 70)
    engine = "MediaPipe" if result.get("pose_engine") == "mediapipe" else "YOLO"

    return {
        # 标识
        "CRF编号": crf_id,
        "分析日期": datetime.now().strftime("%Y-%m-%d"),
        "姿态引擎": engine,

        # G1 运动学
        "G1a_最大膝屈曲角度_deg": _r1(biomech.get("max_flexion")),
        "G1b_膝关节ROM_deg": _r1(biomech.get("rom")),
        "G1c_峰值角速度_deg_s": _r1(biomech.get("peak_angular_vel")),
        "G1d_COP力臂使用": "是" if biomech.get("cop_moment_arm_used") else "否",

        # G2 步态
        "G2a_步速_m_s": _r2(gait.get("gait_speed_ms")),
        "G2b_步频_步每分": _r0(gait.get("cadence_steps_per_min")),
        "G2c_支撑相百分比": _r1(gait.get("stance_percentage")),
        "G2d_步速百分位": _r1(gait.get("speed_percentile")),

        # G3 动力学
        "G3a_伸膝峰值力矩_Nm": _r1(biomech.get("peak_ext_torque")),
        "G3b_屈膝峰值力矩_Nm": _r1(biomech.get("peak_flex_torque")),
        "G3c_力矩体重比_Nm_kg": _r2(biomech.get("peak_ext_torque", 0) / bw if bw > 0 else 0),
        "G3d_GRF峰值_N": _r0(biomech.get("grf_peak_N")),
        "G3e_GRF峰值比BW": _r2(biomech.get("grf_peak_BW_ratio")),
        "G3f_总做功_J": _r1(biomech.get("total_work")),
        "G3g_RFD_Nm_s": _r1(biomech.get("rfd")),
        "G3h_平滑度指数": _r1(biomech.get("smoothness_idx")),

        # G4 肌力评分
        "G4a_股四头肌评分": _r1(result.get("ms_quad") or biomech.get("muscle_strength", {}).get("quad")),
        "G4b_腘绳肌评分": _r1(result.get("ms_ham") or biomech.get("muscle_strength", {}).get("ham")),
        "G4c_腓肠肌评分": _r1(result.get("ms_gastroc") or biomech.get("muscle_strength", {}).get("gastroc")),
        "G4d_综合肌力评分": _r1(result.get("ms_composite") or biomech.get("muscle_strength", {}).get("composite")),

        # G5 LSI
        "G5a_力矩LSI_pct": _r1(result.get("lsi")),
        "G5b_ROM_LSI_pct": _r1(result.get("lsi_rom")),
        "G5c_肌力LSI_pct": _r1(result.get("lsi_strength")),

        # 力矩百分位
        "伸膝力矩百分位_P": _r1(biomech.get("norm_percentile")),
        "伸膝力矩Z分数": _r2(biomech.get("norm_zscore")),
        "力矩参考人群": str(biomech.get("norm_age_gender", "")),
    }


def _r0(val):
    """保留 0 位小数"""
    try:
        return int(round(float(val)))
    except (TypeError, ValueError):
        return ""


def _r1(val):
    """保留 1 位小数"""
    try:
        return round(float(val), 1)
    except (TypeError, ValueError):
        return ""


def _r2(val):
    """保留 2 位小数"""
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return ""


# ══════════════════════════════════════════════════════════════
#  单例统计分析（对比等速仪金标准）
# ══════════════════════════════════════════════════════════════
def compute_validation_metrics(video_torque: float, iso_torque: float):
    """计算单例视频估算 vs 等速仪金标准的偏差指标。

    返回:
        {"bias_Nm": float, "bias_pct": float, "absolute_error_Nm": float}
    """
    bias = video_torque - iso_torque
    bias_pct = (bias / iso_torque * 100) if iso_torque > 0 else 0
    return {
        "bias_Nm": round(bias, 1),
        "bias_pct": round(bias_pct, 1),
        "absolute_error_Nm": round(abs(bias), 1),
    }
