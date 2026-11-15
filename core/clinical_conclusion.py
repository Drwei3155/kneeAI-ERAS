"""
clinical_conclusion.py
临床结论生成器 - 将分析数据转化为医生可读的结论
"""

from typing import Dict, List


def generate_clinical_conclusion(bio: dict, lsi: dict, seg, gait_metrics: dict = None,
                                  functional_lsi: float = 0.0) -> dict:
    """
    生成临床结论

    参数:
        bio: 生物力学分析结果（来自 BiomechEngine.process()）
        lsi: LSI计算结果
        seg: 体段参数（BodySegmentParams）
        gait_metrics: 步态指标（可选）
        functional_lsi: 闭链功能性LSI（单腿蹲等，0-200%），I5新增

    返回:
        结构化的临床结论字典
    """
    conclusions = []
    warnings = []
    suggestions = []
    achievements = []  # 已达成的目标
    
    # ═══════════════════════════════════════════════════════════════
    # 1. 股四头肌肌力评估
    # 阈值(80/60/40): 经验性划分, 未经ROC分析验证
    # 参考 Ploutz-Snyder 2002: 3.0-3.5 Nm/kg功能性阈值
    # ═══════════════════════════════════════════════════════════════
    quad_score = bio.get('quad_strength', bio.get('quad', 0))
    if quad_score >= 80:
        conclusions.append(f"🟢 股四头肌肌力良好（{quad_score:.0f}分）")
        achievements.append("股四头肌肌力达标")
    elif quad_score >= 60:
        conclusions.append(f"🟡 股四头肌肌力中等（{quad_score:.0f}分），有提升空间")
        suggestions.append("强化股四头肌训练（直腿抬高、靠墙静蹲）")
    elif quad_score >= 40:
        conclusions.append(f"🟠 股四头肌肌力不足（{quad_score:.0f}分）")
        suggestions.append("重点加强股四头肌力量，建议闭链训练")
        warnings.append("股四头肌肌力不足，影响膝关节稳定性")
    else:
        conclusions.append(f"🔴 股四头肌肌力严重不足（{quad_score:.0f}分）")
        suggestions.append("需要系统性肌力康复训练，建议物理治疗师指导")
        warnings.append("股四头肌肌力严重不足，存在跌倒风险")
    
    # ═══════════════════════════════════════════════════════════════
    # 2. 腘绳肌肌力评估
    # ═══════════════════════════════════════════════════════════════
    ham_score = bio.get('ham_strength', bio.get('ham', 0))
    hq_ratio = bio.get('hq_target', 60)  # 腘绳肌/股四头肌比值目标
    
    if ham_score >= 70:
        conclusions.append(f"🟢 腘绳肌肌力良好（{ham_score:.0f}分）")
    elif ham_score >= 50:
        conclusions.append(f"🟡 腘绳肌肌力中等（{ham_score:.0f}分）")
        suggestions.append("增加腘绳肌训练")
    else:
        conclusions.append(f"🟠 腘绳肌肌力不足（{ham_score:.0f}分）")
        suggestions.append("重点强化腘绳肌力量")
    
    # ═══════════════════════════════════════════════════════════════
    # 3. 肢体对称性指数（LSI）
    # ═══════════════════════════════════════════════════════════════
    lsi_value = lsi.get('lsi', 0) if isinstance(lsi, dict) else lsi
    lsi_flag = lsi.get('flag', '') if isinstance(lsi, dict) else ''
    
    if lsi_value >= 90:
        conclusions.append(f"🟢 肢体对称性优秀（LSI={lsi_value:.0f}%，{lsi_flag}）")
        achievements.append("肢体对称性达标，可考虑重返运动")
    elif lsi_value >= 75:
        conclusions.append(f"🟡 肢体对称性良好（LSI={lsi_value:.0f}%，{lsi_flag}）")
        suggestions.append("继续双侧对称性训练，逐步增加患侧负荷")
    elif lsi_value >= 60:
        conclusions.append(f"🟠 肢体对称性一般（LSI={lsi_value:.0f}%，存在功能差异）")
        suggestions.append("重点强化患侧单腿训练，改善对称性")
        warnings.append("患侧与健侧力量差异明显")
    else:
        conclusions.append(f"🔴 肢体对称性严重不足（LSI={lsi_value:.0f}%）")
        suggestions.append("建议系统评估后制定个性化康复方案")
        warnings.append("患侧功能明显受限")
    
    # ═══════════════════════════════════════════════════════════════
    # 4. 关节活动度（ROM）
    # ═══════════════════════════════════════════════════════════════
    rom = bio.get('max_flexion', 0)
    stage_targets = seg.get_stage_targets()
    target_rom = stage_targets.get('rom', 120)
    
    if rom >= target_rom:
        conclusions.append(f"🟢 关节活动度达标（{rom:.0f}° ≥ {target_rom}°）")
        achievements.append(f"屈膝角度达标（{rom:.0f}°）")
    elif rom >= target_rom * 0.8:
        conclusions.append(f"🟡 关节活动度接近达标（{rom:.0f}° / {target_rom}°）")
        suggestions.append("继续被动+主动ROM训练，每天2-3次")
    else:
        conclusions.append(f"🔴 关节活动度明显不足（{rom:.0f}° < {target_rom}°）")
        suggestions.append("增加被动屈曲训练，CPM使用，热身后训练")
        warnings.append("关节活动度受限，影响功能恢复")
    
    # ═══════════════════════════════════════════════════════════════
    # 5. 步态评估（如有）
    # ═══════════════════════════════════════════════════════════════
    if gait_metrics:
        gait_speed = gait_metrics.get('gait_speed_ms', 0)
        target_speed = stage_targets.get('gait_speed', 1.0)
        
        if gait_speed >= target_speed:
            conclusions.append(f"🟢 步速达标（{gait_speed:.2f}m/s）")
            achievements.append("步速达到康复目标")
        elif gait_speed >= 0.7:
            conclusions.append(f"🟡 步速偏慢（{gait_speed:.2f}m/s），建议增加步行训练")
            suggestions.append("每天进行15-20分钟步行训练")
        elif gait_speed >= 0.5:
            conclusions.append(f"🟠 步速明显偏慢（{gait_speed:.2f}m/s）")
            suggestions.append("在安全环境下进行步行训练，可使用拐杖辅助")
        else:
            conclusions.append(f"🔴 步速严重不足（{gait_speed:.2f}m/s）")
            warnings.append("步行功能受限，建议使用辅助器具")
        
        # 步频
        cadence = gait_metrics.get('cadence_steps_per_min', 0)
        if cadence > 0:
            if cadence >= 100:
                conclusions.append(f"🟢 步频正常（{cadence:.0f}步/分钟）")
            elif cadence >= 80:
                conclusions.append(f"🟡 步频偏慢（{cadence:.0f}步/分钟）")
    
    # ═══════════════════════════════════════════════════════════════
    # 6. 术后康复阶段
    # ═══════════════════════════════════════════════════════════════
    post_op_stage = seg.post_op_stage
    weeks = seg.weeks_post_op
    
    stage_info = {
        "急性期": {"desc": "早期康复阶段，重点：控制疼痛、消肿、被动活动", "focus": "保护"},
        "亚急性期": {"desc": "中期康复阶段，重点：主动活动、肌力训练、步态训练", "focus": "强化"},
        "功能恢复期": {"desc": "功能恢复阶段，重点：肌力强化、平衡训练、上下楼梯", "focus": "恢复"},
        "功能强化期": {"desc": "功能强化阶段，重点：运动专项训练、重返运动", "focus": "提升"}
    }
    
    current_stage = stage_info.get(post_op_stage, stage_info["功能恢复期"])
    conclusions.insert(0, f"📅 术后{weeks:.0f}周，{post_op_stage}，{current_stage['desc']}")
    
    # ═══════════════════════════════════════════════════════════════
    # 7. GRF解读（如有）
    # ═══════════════════════════════════════════════════════════════
    grf_interp = bio.get('grf_interpretation', {})
    if grf_interp.get('interpretation'):
        conclusions.append(f"📊 {grf_interp['interpretation']}")
        
        # 根据GRF水平给出建议
        grf_level = grf_interp.get('level', '')
        if grf_level == 'mild':
            suggestions.append("闭链负重训练，逐渐增加承重")
        elif grf_level == 'moderate':
            suggestions.append("在安全环境下进行部分负重训练")
            warnings.append("下肢承重能力不足，注意防跌倒")
        elif grf_level == 'severe':
            suggestions.append("建议评估后制定安全的重力负荷方案")
            warnings.append("严重承重不足，需重点关注")

    # ═══════════════════════════════════════════════════════════════
    # 8. 闭链功能性LSI（I5: 单腿蹲等，Grindem 2016 r=0.82）
    # ═══════════════════════════════════════════════════════════════
    if functional_lsi > 0:
        if functional_lsi >= 90:
            conclusions.append(f"🟢 功能性LSI达标（{functional_lsi:.0f}%，≥90%），负重对称良好")
            achievements.append(f"闭链功能性对称达标（{functional_lsi:.0f}%）")
        elif functional_lsi >= 75:
            conclusions.append(f"🟡 功能性LSI中等（{functional_lsi:.0f}%，75-90%），患侧负重偏弱")
            suggestions.append("加强单侧负重训练，改善功能性对称")
        else:
            conclusions.append(f"🔴 功能性LSI不足（{functional_lsi:.0f}%<75%），负重明显不对称")
            warnings.append("负重下患侧功能明显受限，建议系统增强闭链训练")

    # ═══════════════════════════════════════════════════════════════
    # 9. 综合评估
    # ═══════════════════════════════════════════════════════════════
    overall_status = _get_overall_status(quad_score, lsi_value, rom, target_rom,
                                         functional_lsi=functional_lsi)
    color_code = _get_color_code(quad_score, lsi_value)
    
    # 去重建议
    suggestions = list(dict.fromkeys(suggestions))
    warnings = list(dict.fromkeys(warnings))
    
    return {
        "summary": conclusions[0] if conclusions else "分析完成",
        "conclusions": conclusions,
        "suggestions": suggestions[:5],  # 最多5条建议
        "warnings": warnings,
        "achievements": achievements,
        "overall_status": overall_status,
        "color_code": color_code,
        "post_op_stage": post_op_stage,
        "stage_focus": current_stage['focus'],
    }


def _get_overall_status(quad_score: float, lsi_value: float, rom: float, target_rom: float,
                         functional_lsi: float = 0.0) -> str:
    """综合评估康复进展（I5: 融合闭链功能性LSI，权重基于Grindem 2016 r=0.82）"""
    # 如果有功能性LSI，将其与等速/步态LSI融合
    if functional_lsi > 0:
        blended_lsi = lsi_value * 0.65 + functional_lsi * 0.35
    else:
        blended_lsi = lsi_value

    if quad_score >= 70 and blended_lsi >= 80 and rom >= target_rom:
        return "progressing_well"
    elif quad_score >= 50 and blended_lsi >= 60 and rom >= target_rom * 0.7:
        return "moderate_progress"
    else:
        return "needs_attention"


def _get_color_code(quad_score: float, lsi_value: float, functional_lsi: float = 0.0) -> str:
    """获取UI颜色编码（I5: 融合功能性LSI）"""
    blended = lsi_value if functional_lsi <= 0 else (lsi_value * 0.65 + functional_lsi * 0.35)
    if quad_score >= 70 and blended >= 80:
        return "#22c55e"
    elif quad_score >= 50 and blended >= 60:
        return "#eab308"
    else:
        return "#ef4444"


def generate_patient_report(bio: dict, lsi: dict, seg, gait_metrics: dict = None) -> str:
    """
    生成面向患者的文字报告
    """
    conclusion = generate_clinical_conclusion(bio, lsi, seg, gait_metrics)
    
    report_lines = []
    report_lines.append("=" * 50)
    report_lines.append("膝关节康复评估报告")
    report_lines.append("=" * 50)
    report_lines.append("")
    report_lines.append("【核心结论】")
    report_lines.append(conclusion['summary'])
    report_lines.append("")
    
    report_lines.append("【详细分析】")
    for line in conclusion['conclusions']:
        report_lines.append(f"  {line}")
    report_lines.append("")
    
    if conclusion['achievements']:
        report_lines.append("【已达成的目标】")
        for line in conclusion['achievements']:
            report_lines.append(f"  ✅ {line}")
        report_lines.append("")
    
    if conclusion['suggestions']:
        report_lines.append("【康复建议】")
        for line in conclusion['suggestions']:
            report_lines.append(f"  📝 {line}")
        report_lines.append("")
    
    if conclusion['warnings']:
        report_lines.append("【注意事项】")
        for line in conclusion['warnings']:
            report_lines.append(f"  ⚠️ {line}")
        report_lines.append("")
    
    report_lines.append("=" * 50)
    report_lines.append("本报告仅供参考，具体康复方案请咨询专业医师")
    
    return "\n".join(report_lines)