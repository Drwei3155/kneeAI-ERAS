"""
llm_advisor.py — 智能康复顾问 v3
专门适配 DeepSeek API，整合所有新指标：双侧LSI、步态参数、闭链运动、术后分期目标、正常值百分位
"""
import openai
import os
from typing import Dict, Any


# ══════════════════════════════════════════════════════════════
#  本地规则处方生成（API 失败时的兜底，无需联网）
# ══════════════════════════════════════════════════════════════
def generate_prescription_local(data: dict) -> str:
    """本地规则生成康复处方（当 DeepSeek API 不可用时的备用方案）

    阈值参考:
    - ROM: 0.75×target = 优先干预 (Brinlee 2022: 10.1177/19417381211056873)
    - 力矩: 0.5×tmax=早期, 0.8×tmax=进阶 (Ploutz-Snyder 2002)
    - CKC LSI: <75%=不足, <90%=中等 (Grindem 2016: 10.1136/bjsports-2016-096031)
    - 外翻: >15°=警告 (Hewett 2005: 10.1177/0363546504269591)
    - H/Q: >60%=目标, >70%=进阶 (Owoeye 2024: 10.70252/KOZO5621)
    """
    flex      = data.get("max_flexion",        0)
    quad      = data.get("quad_strength",      0)
    ham       = data.get("ham_strength",       0)
    lsi       = data.get("lsi", data.get("lsi_video", data.get("symmetry_index", 0)))
    pvel      = data.get("peak_angular_vel",   0)
    ptorq     = data.get("peak_ext_torque",    0)
    bw        = data.get("body_weight",        70)
    # Ploutz-Snyder 2002 (10.1093/gerona/57.4.B144): 3.5 Nm/kg为功能性阈值上限
    tmax      = data.get("torq_max_quad",      bw * 3.5)
    gs        = data.get("gait_speed_ms",      0)
    cad       = data.get("cadence_steps_per_min", 0)
    stage     = data.get("post_op_stage",      "")
    targets   = data.get("stage_targets",      {})
    stype     = data.get("surgery_type",       "其他")
    norm_pct  = data.get("norm_percentile",    0)
    ckc_flex  = data.get("ckc_max_flexion",    0)
    ckc_lsi   = data.get("ckc_functional_lsi", 0)
    ckc_valgus= data.get("ckc_valgus",         0)

    rom_tgt   = targets.get("rom",       120)   # 正常ROM≈130-135°(Brinlee 2022)
    gs_tgt    = targets.get("gait_speed", 0.8)  # AWGS 2019肌少症诊断切点
    lsi_tgt   = targets.get("lsi",        85)   # 中期康复LSI标准 (Grindem 2016)

    rx = []

    # ── 1. 关节活动度 ──
    if flex < rom_tgt * 0.75:
        rx.append(("关节活动度训练（优先级：高）", [
            f"CPM机被动屈膝：当前{flex:.0f}°+10°，30 min/次，2次/日",
            "仰卧足跟滑行：终末角度保持10秒，20次/组，3组/日",
            "热敷后牵伸：10分钟热敷+5分钟牵伸，2次/日",
        ], f"4周目标：{rom_tgt*0.75:.0f}°（当前{flex:.0f}°）"))
    elif flex < rom_tgt:
        rx.append(("关节活动度训练", [
            "主动辅助屈膝：毛巾辅助保持15秒，15次/组，3组/日",
            "骑固定自行车：低阻力，15-20 min/次",
            "俯卧屈膝牵伸：靠近目标角度保持20秒，3组",
        ], f"目标：{rom_tgt}°（当前{flex:.0f}°）"))
    else:
        rx.append(("关节活动度维持", [
            "全范围功能性深蹲：10次/组，3组/日",
        ], f"维持全范围活动 ✅（{flex:.0f}°）"))

    # ── 2. 步速/步行功能 ──
    if gs > 0 and gs < gs_tgt:
        rx.append(("步行功能训练", [
            f"平地步行：每次20-30 min，逐步提速（当前{gs:.2f} m/s，目标{gs_tgt} m/s）",
            "节拍器辅助训练：初始步频80步/min，每周+5步/min",
            "室内折返步行：10米×10次，专注迈步长度",
        ], f"步速目标≥{gs_tgt} m/s（当前{gs:.2f} m/s）"))
    elif gs >= gs_tgt:
        rx.append(("步行功能强化", [
            f"步速{gs:.2f} m/s ✅，可进入功能强化",
            "上下楼梯训练：单步交替，15次/组",
            "社区步行：每次30-40 min",
        ], "维持步行能力 ✅"))

    # ── 3. 股四头肌训练（开链+闭链） ──
    if ptorq < tmax * 0.5:
        rx.append(("股四头肌训练（早期）", [
            f"当前力矩{ptorq:.1f} N·m，个体上限{tmax:.0f} N·m",
            "直腿抬高：保持5秒，20次/组，4组/日",
            "靠墙静蹲：膝屈60°，从30秒→60秒，3组/日",
            "踝泵运动：每小时20次（预防DVT）",
        ], f"力矩目标>{tmax*0.6:.0f} N·m"))
    elif ptorq < tmax * 0.8:
        rx.append(("股四头肌训练（进阶）", [
            "腿举机：体重60%，15次/组，3组",
            "半蹲0-60°：渐进负重，每周+5%体重",
            "台阶踏步：10 cm台阶，20次/组",
        ], f"力矩目标>{tmax*0.85:.0f} N·m"))
    else:
        rx.append(("股四头肌强化（高阶）", [
            f"力矩{ptorq:.1f} N·m ✅（已达上限{ptorq/tmax*100:.0f}%）",
            "单腿深蹲：5次/组，3组",
            "等速离心训练：60°/s",
        ], "维持高水平肌力 ✅"))

    # ── 4. 闭链运动（如有CKC数据）──
    if ckc_flex > 0:
        ckc_items = [f"负重最大屈曲{ckc_flex:.0f}°，功能LSI {ckc_lsi:.0f}%"]
        if ckc_lsi < 75:
            ckc_items += [
                "单腿站立负重深蹲：患侧3次/组，渐进增加",
                "坐-站训练：从高椅开始，逐步降低座位高度",
            ]
        elif ckc_lsi < 90:
            ckc_items += [
                "单腿蹲：目标5次×3组，控制膝外翻<10°",
                "弓步蹲：前后各20次/组",
            ]
        else:
            ckc_items.append("单腿跳测试LSI达标后可考虑重返运动")
        if ckc_valgus > 15:
            ckc_items.append(f"⚠️ 外翻{ckc_valgus:.0f}° 偏大：加强蚌式运动、侧卧抬腿（臀中肌）")
        rx.append(("闭链运动训练", ckc_items,
                   f"功能LSI目标≥{lsi_tgt}%（当前{ckc_lsi:.0f}%）"))

    # ── 5. H/Q & 腘绳肌 ──
    if ham < 60:
        rx.append(("腘绳肌强化", [
            "俯卧屈膝15次/组，4组",
            "桥式运动：双侧20次→单侧10次，3组",
        ], "H/Q比目标≥60%"))
    else:
        rx.append(("腘绳肌强化（进阶）", [
            "北欧离心训练：5次/组",
            "罗马尼亚硬拉：体重30%，12次/组",
        ], "H/Q比目标≥70%"))

    # ── 6. 对称性 ──
    if lsi < lsi_tgt:
        rx.append(("双侧对称性训练", [
            f"双侧LSI {lsi:.0f}%（目标≥{lsi_tgt}%）",
            "单腿平衡：睁眼30秒→闭眼20秒，患侧强化",
            "侧向跨步：患侧主导，20次/组",
        ], f"LSI目标≥{lsi_tgt}%"))

    # ── 7. 分期注意事项 ──
    if stage in ("急性期","亚急性期"):
        rx.append(("⚠️ 本阶段注意事项（重要）", [
            "禁止高冲击活动（跑步、跳跃、旋转）",
            "关节明显肿胀时停止训练，抬高患肢冰敷",
            "严格按照负重进阶方案，不可急于加速",
            f"{stype}：请遵守移植物/假体保护原则",
        ], f"当前阶段：{stage}，以安全为第一原则"))

    # 生成HTML
    html = f"<h3>本地规则康复处方（{stage}）</h3>"
    for cat, items, goal in rx:
        html += f"<h4>{cat}</h4><ul>"
        for item in items:
            html += f"<li>{item}</li>"
        html += f"</ul><p><b>目标：{goal}</b></p><hr>"
    return html


# ══════════════════════════════════════════════════════════════
#  LLM 处方生成（DeepSeek API）
# ══════════════════════════════════════════════════════════════
class LLMAdvisor:
    """
    DeepSeek 智能康复顾问
    优先联网调用 DeepSeek API，失败时自动回退本地规则
    """

    def __init__(self,
                 api_key: str = None,
                 base_url: str = "https://api.deepseek.com",
                 model: str = "deepseek-chat"):
        """
        初始化 DeepSeek 客户端

        Args:
            api_key: DeepSeek API密钥（如果为None，则从环境变量 DEEPSEEK_API_KEY 读取）
            base_url: API地址（默认DeepSeek官方地址）
            model: 模型名称（deepseek-chat 或 deepseek-reasoner）
        """
        # 优先使用传入的 key，其次环境变量 DEEPSEEK_API_KEY，最后尝试 OPENAI_API_KEY
        if api_key is None:
            api_key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY")

        if not api_key:
            raise ValueError(
                "未找到 DeepSeek API Key！\n"
                "请通过以下任一方式提供：\n"
                "1. 传入参数：LLMAdvisor(api_key='sk-xxx')\n"
                "2. 设置环境变量：DEEPSEEK_API_KEY=sk-xxx\n"
                "3. 设置环境变量：OPENAI_API_KEY=sk-xxx"
            )

        self.client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url
        )
        self.model = model
        self.base_url = base_url

    def generate_prescription(self, patient_info: Dict[str, Any],
                             eval_results: Dict[str, Any]) -> str:
        """
        生成康复处方（优先使用DeepSeek，失败时回退本地规则）

        Args:
            patient_info: 患者基本信息（手术类型、术后周数、年龄、性别、体重）
            eval_results: 评估结果（包含ROM、肌力、步态、LSI等所有指标）

        Returns:
            格式化的康复处方文本
        """
        p = patient_info
        r = eval_results

        # ── 提取核心指标 ──
        stype    = p.get('surgery_type',          '膝关节手术')
        weeks    = p.get('weeks_post_op',          0)
        age      = p.get('age',                   40)
        gender   = p.get('gender',               '男')
        bw       = p.get('weight',                70)

        stage    = r.get('post_op_stage',         '未知')
        targets  = r.get('stage_targets',         {})

        # 开链指标
        flex     = r.get('max_flexion',           0)
        ptorq    = r.get('peak_ext_torque',       0)
        rfd      = r.get('rfd',                   0)
        pvel     = r.get('peak_angular_vel',      0)
        smooth   = r.get('smoothness_idx',        0)
        work     = r.get('total_work',            0)
        norm_pct = r.get('norm_percentile',       0)
        spec_torq= r.get('spec_torque',           0)

        # 双侧 LSI
        lsi_t    = r.get('lsi', r.get('lsi_video', 0))
        lsi_f    = r.get('lsi_flexion', {})
        lsi_f_val= lsi_f.get('lsi',0) if isinstance(lsi_f,dict) else float(lsi_f or 0)
        bil      = r.get('bilateral', {})
        hlt_torq = bil.get('hlt_peak_ext_torque', 0)
        hlt_flex = bil.get('hlt_max_flexion', 0)

        # 步态
        gs       = r.get('gait_speed_ms',         0)
        cadence  = r.get('cadence_steps_per_min', 0)
        stance_p = r.get('mean_stance_pct',       0)
        st_torq  = r.get('stance_peak_ext_torque',0)

        # 闭链
        ckc_flex = r.get('ckc_max_flexion',       0)
        ckc_lsi  = r.get('ckc_functional_lsi',    0)
        ckc_valgus=r.get('ckc_valgus',            0)
        ckc_score= r.get('ckc_score',             0)

        # 等速仪（如有）
        iso_quad = r.get('quad_iso', 0)
        iso_ham  = r.get('ham_iso',  0)
        iso_qlsi = (iso_quad / hlt_torq * 100) if hlt_torq > 0 and iso_quad > 0 else 0

        # 构建 Prompt
        prompt = f"""
你是一位资深的骨科康复专家，专注于膝关节术后加速康复（ERAS）。
请根据以下 AI 视觉系统采集的全面评估数据，为患者制定一份个性化的循证康复处方。

━━━━ 患者基本信息 ━━━━
手术类型：{stype}
术后时间：第 {weeks:.0f} 周（{stage}）
年龄：{age} 岁  | 性别：{gender}  | 体重：{bw} kg

━━━━ 本阶段康复目标（基于循证指南） ━━━━
ROM 目标：≥{targets.get('rom',120)}°     当前：{flex:.0f}°
LSI 目标：≥{targets.get('lsi',85)}%      当前（视频双侧）：{lsi_t:.0f}%
步速目标：≥{targets.get('gait_speed',0.8)} m/s  当前：{gs:.2f} m/s
步频目标：≥{targets.get('cadence',100)} 步/min  当前：{cadence:.0f} 步/min

━━━━ 开链步态分析数据 ━━━━
最大屈曲角：{flex:.0f}°  | 峰值伸膝力矩：{ptorq:.1f} N·m
  ↳ 体重归一化：{spec_torq:.2f} N·m/kg（同龄同性别 P{norm_pct:.0f} 百分位）
  ↳ 健侧对照：{hlt_torq:.1f} N·m | 力矩LSI：{lsi_t:.1f}%
  ↳ 屈曲LSI：{lsi_f_val:.0f}%（患侧{flex:.0f}° vs 健侧{hlt_flex:.0f}°）
峰值角速度：{pvel:.0f} °/s  | 爆发力RFD：{rfd:.0f} N·m/s
运动平滑度：{smooth:.0f}/100  | 总功：{work:.0f} J
支撑相峰力矩：{st_torq:.1f} N·m  | 支撑相占比：{stance_p:.0f}%

━━━━ 闭链运动评估数据{' (已测)' if ckc_flex > 0 else ' (未测，跳过)'}━━━━
{"负重最大屈曲：{:.0f}° | 功能性LSI：{:.0f}% | 膝外翻角：{:.0f}° | 闭链评分：{:.0f}/100".format(ckc_flex,ckc_lsi,ckc_valgus,ckc_score) if ckc_flex > 0 else "（建议补充单腿蹲测试）"}

━━━━ 等速肌力仪数据{' (已测)' if iso_quad > 0 else ' (未测，跳过)'}━━━━
{"患侧股四：{:.0f} N·m | 患侧腘绳：{:.0f} N·m | 等速LSI：{:.0f}%".format(iso_quad,iso_ham,iso_qlsi) if iso_quad > 0 else "（建议补充等速测试以精确校准）"}

━━━━ 请输出以下内容（400字以内，结构清晰）━━━━
1. 【恢复进度评价】：对比同术式同时间段平均水平，客观评价本次评估结果
2. 【主要短板】：从ROM/肌力/步速/对称性中指出最关键的1-2个短板
3. 【7-14天训练计划】：针对短板给出具体动作、组数、频率（请分条列出）
4. 【禁忌与风险提醒】：{stype}在{stage}的特异性禁忌（如：ACL不早于6周深蹲全程）
语言专业且易懂，不要重复数字罗列，直接给出临床建议。
"""

        try:
            # 调用 DeepSeek API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system",
                     "content": "你是一位专注于膝关节ERAS的数字化医疗助手，"
                                "擅长将生物力学数据转化为个性化循证康复处方。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.65,
                max_tokens=800,
                stream=False
            )

            # 返回 DeepSeek 生成的内容
            return response.choices[0].message.content

        except Exception as e:
            # API 失败 → 本地规则兜底
            error_msg = str(e)
            print(f"⚠️ DeepSeek API 调用失败: {error_msg}")
            print("正在使用本地规则生成处方...")

            local_html = generate_prescription_local({
                **eval_results,
                'body_weight': bw,
                'surgery_type': stype
            })

            return f"⚠️ DeepSeek API 暂时不可用（{error_msg}）\n\n已使用本地规则生成处方：\n\n{local_html}"

    def test_connection(self) -> bool:
        """
        测试 DeepSeek API 连接是否正常

        Returns:
            True: 连接正常
            False: 连接失败
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "测试连接"}],
                max_tokens=10
            )
            return True
        except Exception as e:
            print(f"连接测试失败: {e}")
            return False
