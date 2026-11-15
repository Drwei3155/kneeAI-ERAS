"""
pdf_generator.py — PDF 报告生成器 v2
包含：双侧LSI、步态指标、闭链运动评估、术后分期目标、正常值百分位
"""
import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle,
    Paragraph, Spacer, Image, HRFlowable
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ── 字体注册（自动回退）──
_FONT_CANDIDATES = [
    ("SimSun",  "C:/Windows/Fonts/simsun.ttc"),
    ("MsYaHei", "C:/Windows/Fonts/msyh.ttc"),
    ("SimHei",  "C:/Windows/Fonts/simhei.ttf"),
]
_FONT_NAME = "Helvetica"
for _name, _path in _FONT_CANDIDATES:
    try:
        pdfmetrics.registerFont(TTFont(_name, _path))
        _FONT_NAME = _name
        break
    except Exception:
        pass


def _style(base, **kwargs):
    """快速创建 ParagraphStyle"""
    s = ParagraphStyle(base + "_custom", parent=getSampleStyleSheet()[base])
    s.fontName = _FONT_NAME
    for k, v in kwargs.items():
        setattr(s, k, v)
    return s


def _tbl(data, col_widths, header_bg=colors.lightsteelblue):
    t = Table(data, colWidths=col_widths)
    style = [
        ('FONTNAME',    (0,0), (-1,-1), _FONT_NAME),
        ('FONTSIZE',    (0,0), (-1,-1), 10),
        ('INNERGRID',   (0,0), (-1,-1), 0.4, colors.grey),
        ('BOX',         (0,0), (-1,-1), 0.8, colors.black),
        ('BACKGROUND',  (0,0), (-1,0),  header_bg),
        ('ALIGN',       (0,0), (-1,-1), 'CENTER'),
        ('VALIGN',      (0,0), (-1,-1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.whitesmoke]),
    ]
    t.setStyle(TableStyle(style))
    return t


class PDFGenerator:
    def __init__(self, hospital_name: str = "XX人民医院"):
        self.hospital_name = hospital_name
        self.fn = _FONT_NAME

    def generate_report(self, output_path: str,
                        patient_info: dict,
                        eval_results: dict,
                        chart_paths: list = None,
                        ckc_results: dict = None):
        doc = SimpleDocTemplate(
            output_path, pagesize=A4,
            leftMargin=40, rightMargin=40,
            topMargin=50, bottomMargin=50
        )

        title_s  = _style("Heading1", fontSize=17, alignment=1, spaceAfter=6)
        h2_s     = _style("Heading2", fontSize=13, spaceBefore=10, spaceAfter=4)
        body_s   = _style("Normal",   fontSize=10, leading=14)
        small_s  = _style("Normal",   fontSize=9,  textColor=colors.grey)
        warn_s   = _style("Normal",   fontSize=10, textColor=colors.red)

        elems = []
        p     = patient_info
        r     = eval_results

        # ══ 标题 ══════════════════════════════════════════════
        elems.append(Paragraph(
            f"<b>{self.hospital_name}  膝关节功能评估报告</b>", title_s))
        elems.append(Paragraph(
            f"报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}  |  "
            f"系统版本：AI随访 v7.0", small_s))
        elems.append(HRFlowable(width="100%", thickness=1,
                                color=colors.lightsteelblue))
        elems.append(Spacer(1, 8))

        # ══ 一、患者基本信息 ══════════════════════════════════
        elems.append(Paragraph("一、患者基本信息", h2_s))
        is_preop = (p.get('surgery_date','') == '术前')
        weeks = p.get('weeks_post_op', 0)
        stage = "术前评估" if is_preop else r.get('post_op_stage', '')
        postop_time = "术前" if is_preop else f"{weeks:.0f} 周"
        pdata = [
            ["姓名", p.get('name',''), "性别", p.get('gender',''), "年龄", f"{p.get('age','')} 岁"],
            ["体重", f"{p.get('weight','')} kg", "身高", f"{p.get('height','')} cm",
             "手术侧", p.get('surgery_side','')],
            ["手术类型", p.get('surgery_type',''), "手术日期", p.get('surgery_date',''),
             "术后时间", postop_time],
            ["康复分期", stage, "摄像头模式", r.get('camera_mode','single'),
             "分析侧别", r.get('side_analyzed','')],
        ]
        elems.append(_tbl(pdata, [55,80,40,70,45,70], header_bg=colors.lightgrey))
        elems.append(Spacer(1,10))

        # ══ 二、本阶段康复目标 ════════════════════════════════
        targets = r.get('stage_targets', {})
        if targets:
            elems.append(Paragraph("二、本阶段康复目标（循证指南参考值）", h2_s))
            elems.append(Paragraph(
                f"[{p.get('surgery_type','')} · {stage}]  {targets.get('desc','')}", body_s))
            tgt_data = [
                ["指标", "目标值", "当前值", "状态"],
                ["ROM（屈曲）", f"≥{targets.get('rom',120)}°",
                 f"{r.get('max_flexion',0):.0f}°",
                 "✅" if r.get('max_flexion',0) >= targets.get('rom',120) else "⚠️"],
                ["双侧LSI", f"≥{targets.get('lsi',85)}%",
                 f"{r.get('lsi',r.get('lsi_video',0)):.0f}%",
                 "✅" if r.get('lsi',0) >= targets.get('lsi',85) else "⚠️"],
                ["步速", f"≥{targets.get('gait_speed',0.8)} m/s",
                 f"{r.get('gait_speed_ms',0):.2f} m/s",
                 "✅" if r.get('gait_speed_ms',0) >= targets.get('gait_speed',0.8) else "⚠️"],
                ["步频", f"≥{targets.get('cadence',100)} 步/min",
                 f"{r.get('cadence_steps_per_min',0):.0f} 步/min",
                 "✅" if r.get('cadence_steps_per_min',0) >= targets.get('cadence',100) else "⚠️"],
            ]
            elems.append(_tbl(tgt_data, [100,100,100,60]))
            elems.append(Spacer(1,10))

        # ══ 三、步态开链分析 ══════════════════════════════════
        elems.append(Paragraph("三、步态分析（开链）", h2_s))

        # 正常值百分位说明
        norm_pct = r.get('norm_percentile', 0)
        np_txt   = r.get('norm_interpretation', '')
        elems.append(Paragraph(
            f"体重归一化峰值力矩：{r.get('spec_torque',0):.2f} N·m/kg  "
            f"→ 同龄同性别 <b>P{norm_pct:.0f}</b>  {np_txt}", body_s))
        elems.append(Spacer(1,4))

        kin_data = [
            ["评估项", "患侧", "健侧", "LSI", "参考范围"],
            ["最大屈曲角",
             f"{r.get('max_flexion',0):.0f}°",
             f"{r.get('hlt_max_flexion',r.get('bilateral',{}).get('hlt_max_flexion',0)):.0f}°",
             f"{self._lsi_val(r.get('lsi_flexion',0)):.0f}%",
             "≥120°（功能）"],
            ["峰值伸膝力矩",
             f"{r.get('peak_ext_torque',0):.1f} N·m",
             f"{r.get('hlt_peak_ext_torque',r.get('bilateral',{}).get('hlt_peak_ext_torque',0)):.1f} N·m",
             f"{self._lsi_val(r.get('lsi_torque',r.get('lsi',0))):.0f}%",
             "LSI ≥85%"],
            ["步速",
             f"{r.get('gait_speed_ms',0):.2f} m/s",
             f"{r.get('hlt_gait_speed',r.get('bilateral',{}).get('hlt_gait_speed',0)):.2f} m/s",
             f"{self._lsi_val(r.get('lsi_gait_speed',0)):.0f}%",
             "≥1.2 m/s（社区步行）"],
            ["ROM（总范围）",
             f"{r.get('rom',0):.0f}°", "—", "—", "—"],
            ["爆发力RFD",
             f"{r.get('rfd',0):.0f} N·m/s", "—", "—", "—"],
            ["运动平滑度",
             f"{r.get('smoothness_idx',0):.0f}/100", "—", "—", "—"],
        ]
        elems.append(_tbl(kin_data, [110,80,80,55,100]))
        elems.append(Spacer(1,4))

        # 步态分期力矩
        st_torq = r.get('stance_peak_ext_torque',0)
        sw_torq = r.get('swing_peak_ext_torque',0)
        if st_torq > 0 or sw_torq > 0:
            elems.append(Paragraph(
                f"支撑相峰力矩：{st_torq:.1f} N·m  |  "
                f"摆动相峰力矩：{sw_torq:.1f} N·m  |  "
                f"支撑相占比：{r.get('mean_stance_pct',0):.0f}%  |  "
                f"步频：{r.get('cadence_steps_per_min',0):.0f} 步/min  |  "
                f"步数：{r.get('n_steps',0)} 步", body_s))
        elems.append(Spacer(1,10))

        # ══ 四、双侧LSI对称性 ════════════════════════════════
        lsi_t = self._lsi_val(r.get('lsi_torque', r.get('lsi',0)))
        lsi_f = self._lsi_val(r.get('lsi_flexion',0))
        lsi_s = self._lsi_val(r.get('lsi_gait_speed',0))
        elems.append(Paragraph("四、双侧对称性指数（LSI）", h2_s))
        elems.append(Paragraph(
            "LSI = 患侧 / 健侧 × 100%。  "
            "≥90%：可重返运动/正常活动；75-90%：接近对称；"
            "<75%：功能差异显著（Grindem 2016）", small_s))
        lsi_data = [
            ["指标", "患侧", "健侧", "LSI", "临床意义"],
            ["峰值力矩",
             f"{r.get('peak_ext_torque',0):.1f} N·m",
             f"{r.get('hlt_peak_ext_torque',0):.1f} N·m",
             f"{lsi_t:.0f}%",
             "✅ 对称" if lsi_t>=90 else ("🟡 接近" if lsi_t>=75 else "🔴 不足")],
            ["最大屈曲",
             f"{r.get('max_flexion',0):.0f}°",
             f"{r.get('hlt_max_flexion',0):.0f}°",
             f"{lsi_f:.0f}%",
             "✅" if lsi_f>=90 else ("🟡" if lsi_f>=75 else "🔴")],
            ["步速",
             f"{r.get('gait_speed_ms',0):.2f} m/s",
             f"{r.get('hlt_gait_speed',0):.2f} m/s",
             f"{lsi_s:.0f}%" if lsi_s>0 else "—",
             "✅" if lsi_s>=90 else ("🟡" if lsi_s>=75 else ("—" if lsi_s==0 else "🔴"))],
        ]
        elems.append(_tbl(lsi_data, [100,85,85,55,100]))
        elems.append(Spacer(1,10))

        # ══ 五、闭链运动评估（如有） ════════════════════════
        ckc = ckc_results or {}
        if not ckc:
            ckc = {k: r.get(k,0) for k in [
                'ckc_max_flexion','ckc_functional_lsi','ckc_valgus','ckc_score',
                'ckc_torque_est','n_reps','hlt_max_flexion']}
        if ckc.get('ckc_max_flexion', ckc.get('max_flexion_ckc',0)) > 0:
            ckc_flex  = ckc.get('ckc_max_flexion', ckc.get('max_flexion_ckc',0))
            ckc_lsi   = ckc.get('ckc_functional_lsi', ckc.get('functional_lsi',0))
            ckc_val   = ckc.get('ckc_valgus', ckc.get('valgus_angle',0))
            ckc_sc    = ckc.get('ckc_score',  ckc.get('ckc_score',0))
            ckc_torq  = ckc.get('ckc_torque_est', ckc.get('peak_torque_est',0))
            ckc_reps  = ckc.get('n_reps',0)
            hlt_ckc   = ckc.get('hlt_max_flexion',0)
            elems.append(Paragraph("五、闭链运动评估（负重状态）", h2_s))
            elems.append(Paragraph(
                "闭链评估在负重条件下测量股四头肌做功能力，与重返运动能力高度相关。",
                small_s))
            ckc_data = [
                ["指标", "患侧", "健侧", "功能LSI", "参考"],
                ["负重最大屈曲", f"{ckc_flex:.0f}°", f"{hlt_ckc:.0f}°",
                 f"{ckc_lsi:.0f}%", "≥90°（上下楼梯）"],
                ["膝外翻角",     f"{ckc_val:.0f}°", "—", "—", "<10°（ACL保护）"],
                ["完成次数",     f"{ckc_reps} 次",  "—", "—", "≥5次/组"],
                ["负重力矩估算", f"{ckc_torq:.0f} N·m", "—", "—", "（参考值）"],
                ["闭链评分",     f"{ckc_sc:.0f}/100", "—", "—", "—"],
            ]
            elems.append(_tbl(ckc_data, [110,75,75,65,100]))
            warns = ckc.get('warnings',[])
            if isinstance(warns, str):
                import json as _j
                try: warns = _j.loads(warns)
                except Exception: warns = []
            for w in warns:
                elems.append(Paragraph(str(w), warn_s))
            elems.append(Spacer(1,10))

        # ══ 六、肌力估算 ══════════════════════════════════════
        elems.append(Paragraph("六、肌力评估", h2_s))
        ms_data = [
            ["肌群", "视频估算（指数）", "等速仪实测（N·m）", "健侧参考（N·m）"],
            ["股四头肌",
             f"{r.get('quad_strength',r.get('quad',0)):.1f}",
             f"{r.get('quad_iso',0):.1f}" if r.get('quad_iso',0) else "—",
             f"{r.get('quad_healthy',0):.1f}" if r.get('quad_healthy',0) else "—"],
            ["腘绳肌",
             f"{r.get('ham_strength',r.get('ham',0)):.1f}",
             f"{r.get('ham_iso',0):.1f}" if r.get('ham_iso',0) else "—",
             f"{r.get('ham_healthy',0):.1f}" if r.get('ham_healthy',0) else "—"],
            ["腓肠肌",
             f"{r.get('gastroc_strength',r.get('gastroc',0)):.1f}", "—", "—"],
        ]
        elems.append(_tbl(ms_data, [100,120,110,100]))
        elems.append(Spacer(1,10))

        # ══ 七、动力学曲线图（如有） ══════════════════════════
        if chart_paths:
            elems.append(Paragraph("七、运动学与动力学曲线", h2_s))
            for cp in chart_paths:
                if os.path.exists(cp):
                    elems.append(Image(cp, width=440, height=200))
            elems.append(Spacer(1,10))

        # ══ 八、康复处方 ══════════════════════════════════════
        sec_n = "八" if chart_paths else "七"
        elems.append(Paragraph(f"{sec_n}、康复处方（AI生成）", h2_s))
        elems.append(Spacer(1,6))
        presc = r.get('prescription','暂无，请咨询临床医师。')
        import re
        presc_clean = re.sub(r'<[^>]+>', '', presc).strip()
        for line in presc_clean.split('\n'):
            line = line.strip()
            if line:
                elems.append(Paragraph(line, body_s))
        elems.append(Spacer(1,20))

        # ══ 页脚 ══════════════════════════════════════════════
        elems.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
        elems.append(Paragraph(
            "本报告由 AI 视觉评估系统辅助生成，仅供临床参考，"
            "最终诊疗决策请遵医嘱。", small_s))
        elems.append(Spacer(1,16))
        elems.append(Paragraph("评估医师签字：____________________", body_s))

        doc.build(elems)
        print(f"报告已生成：{output_path}")
        return output_path

    @staticmethod
    def _lsi_val(v):
        if isinstance(v, dict): return float(v.get('lsi', 0))
        return float(v or 0)
