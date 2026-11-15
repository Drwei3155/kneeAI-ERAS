#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_cn_sync.py — 中文稿同步目标达成核验 (逐项对照 objective)
================================================================================
objective 6 项:
  (1) AB07 数值修正: 46.01 -> 30.91; +103% -> +36%
  (2) WAI -> ICC(2,1): 0.993 -> 0.144; 0.995 -> 0.055; 删除「时序跨受试者保留」论断
  (3) 补入新增章节: 指标更正说明 / 消融设计 / 消融结果 / 跨受试者迁移
  (4) 同步 MDC 量纲 / GRF 模板如实描述 / H/Q 事实更正 / §4.1-§4.4 矛盾消除
  (5) 图片路径可编译
  (6) xelatex 编译通过且无已废弃数值
输出: experiments/results/cn_sync_verification.json
"""
import io, json, re, subprocess, sys
from pathlib import Path

P = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
D = P / "experiments" / "manuscript_frontiers" / "archive" / "CJTER_Chinese"
OUT = P / "experiments" / "results" / "cn_sync_verification.json"

results = []


def chk(item, name, ok, detail=""):
    results.append({"item": item, "check": name, "pass": bool(ok), "detail": detail})
    print(f"  [{'OK ' if ok else '!! '}] ({item}) {name}" + (f"  {detail}" if detail else ""))


for f in ("main_Chinese.tex", "main_CJTER.tex"):
    t = io.open(D / f, encoding="utf-8").read()
    print(f"\n=== {f} ===")

    # 缺陷披露句 ("...46.01 变为 30.91...") 是应当保留的诚信披露, 不计入"残留旧值"。
    # 对全部数值检查统一先在剔除该句后的文本上进行。
    t_disp = t
    for _s in re.split(r"(?<=。)", t):
        if "46.01" in _s and "30.91" in _s:
            t_disp = t_disp.replace(_s, "")
    n_disp = t.count("46.01") - t_disp.count("46.01")

    # (1) AB07 数值
    chk(1, "AB07 RMSE = 30.91 存在", t.count("30.91") > 0, f"x{t.count('30.91')}")
    chk(1, "AB07 RMSE 旧值 46.01 已清除", t_disp.count("46.01") == 0,
        f"x{t_disp.count('46.01')}" + (f" (已豁免缺陷披露 {n_disp} 处)" if n_disp else ""))
    chk(1, "AB07 峰值高估 +36% 存在", ("+36\\%" in t) or ("+36%" in t))
    chk(1, "AB07 旧峰值高估 +103% 已清除", ("+103\\%" not in t) and ("+103%" not in t))
    chk(1, "AB07 峰值估计 85.6 (新) 存在", t.count("85.6") > 0)
    chk(1, "AB07 峰值估计 127.3 (旧) 已清除", t.count("127.3") == 0)

    # (2) 指标替换
    chk(2, "AB06 ICC(2,1) = 0.144 存在", t.count("0.144") > 0, f"x{t.count('0.144')}")
    chk(2, "AB06 旧 WAI 0.993 已清除", t.count("0.993") == 0)
    chk(2, "AB07 ICC(2,1) = 0.055 存在", t.count("0.055") > 0, f"x{t.count('0.055')}")
    chk(2, "AB06 物理 ICC 0.107 存在", t.count("0.107") > 0)
    chk(2, "旧 WAI 0.995/0.996 已清除", t.count("0.995") == 0 and t.count("0.996") == 0)
    chk(2, "废弃指标名 'WAI' 已清除", t.count("WAI") == 0, f"x{t.count('WAI')}")
    chk(2, "'波形一致性指数' 已清除", t.count("波形一致性指数") == 0)
    bad_claim = re.search(r"证实了物理.{0,12}模型以不依赖受试者的方式捕捉", t)
    chk(2, "「时序跨受试者保留」论断已删除 (变体 1)", bad_claim is None)
    # 穷举该类论断的其它措辞变体
    VARIANTS = [
        (r"均\$\\approx\$0\.99", "称两受试者 ICC 均≈0.99"),
        (r"ICC(?:\(2,1\))?的高度一致", "称 ICC 高度一致"),
        (r"波形捕捉的受试者独立性", "称波形捕捉具受试者独立性"),
        (r"捕捉了逆动力学参考的时域波形结构", "称捕捉了参考时域波形结构"),
        (r"时域波形结构（ICC", "称时域波形结构稳定"),
        (r"优异的波形时间", "称波形时间一致性优异"),
        (r"力矩波形一致性大幅超过", "称波形一致性大幅超过基线"),
        (r"ICC\(2,1\)的保持", "称 ICC 得以保持"),
    ]
    for pat, desc in VARIANTS:
        hit = re.search(pat, t)
        chk(2, f"无残留论断: {desc}", hit is None,
            " ".join(t[max(0,hit.start()-40):hit.end()+60].split()) if hit else "")

    # (3) 新增章节
    chk(3, "指标更正说明", "关于 trial 内一致性指标的说明" in t)
    chk(3, "消融设计", "消融设计" in t)
    chk(3, "消融结果", "消融：物理主干与学习校正的贡献" in t)
    chk(3, "跨受试者迁移", "校正能否跨受试者迁移" in t)
    chk(3, "消融表 tab:ablation_cn", "tab:ablation_cn" in t)
    chk(3, "迁移表 tab:transfer_cn", "tab:transfer_cn" in t)

    # (4) 方法学同步
    chk(4, "MDC 存在", "20.4" in t and ("最小可检测变化" in t or "MDC" in t))
    chk(4, "MDC 量纲限定 (不可与肌力缺损直接比较)",
        ("不能与术后文献报告的肌力缺损百分比直接比较" in t) or ("不能与" in t and "肌力缺损" in t))
    chk(4, "GRF 验证小节存在", "地面反作用力估计与跑台实测对照" in t)
    chk(4, "GRF 帧锁定周期如实描述", ("周期由帧数" in t) or ("以帧为单位固定" in t))
    chk(4, "GRF 从不归零已说明", ("从不降至零" in t) or ("恒为正" in t))
    chk(4, "H/Q 来源说明 (峰值屈/伸之比)", "峰值屈肌力矩除以峰值伸肌力矩" in t)
    chk(4, "H/Q 非独立测量已说明", "而非独立的测量" in t or "并非独立的测量" in t)

    # (5) 图片路径
    bad_path = t.count("../figures/") - t.count("../../../figures/")
    chk(5, "图片路径全部为 ../../../figures/", bad_path == 0,
        f"../../../figures/ x{t.count('../../../figures/')}")
    figs = re.findall(r"includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", t)
    missing = [g for g in figs if not (D / (g + ".pdf")).exists()]
    chk(5, "全部图片文件可达", not missing, f"{len(figs)} 个" + (f"，缺失 {missing}" if missing else ""))

    # (6) 编译
    pdf = (D / f).with_suffix(".pdf")
    log = (D / f).with_suffix(".log")
    ok_pdf = pdf.exists()
    pages = ""
    if log.exists():
        m = re.search(r"\((\d+) pages", log.read_text(encoding="utf-8", errors="ignore"))
        pages = m.group(1) + " 页" if m else ""
    warns = 0
    if log.exists():
        warns = len(re.findall(r"Warning: (Label|Reference|Citation)",
                               log.read_text(encoding="utf-8", errors="ignore")))
    chk(6, "PDF 已生成", ok_pdf, pages)
    chk(6, "无未定义引用/标签警告", warns == 0, f"警告 {warns}")

    # 残留总扫描
    # (缺陷披露句已在上面统一剔除, 见 t_disp)
    BAD = {"WAI": "废弃指标", "波形一致性指数": "废弃指标", "0.993": "旧值", "0.995": "旧值",
           "0.996": "旧值", "46.01": "错参数", "127.3": "错参数", "169,461": "错误帧数",
           "+103": "错参数"}
    hits = {k: t_disp.count(k) for k in BAD if t_disp.count(k)}
    note = (str(hits) if hits else "全清") + ((" (已豁免缺陷披露 %d 处)" % n_disp) if n_disp else "")
    chk(6, "无任何已废弃数值", not hits, note)

n_pass = sum(1 for r in results if r["pass"])
print("\n" + "=" * 70)
print(f"合计 {len(results)} 项检查；通过 {n_pass}；未通过 {len(results)-n_pass}")
print("=" * 70)
fails = [r for r in results if not r["pass"]]
for r in fails:
    print(f"  !! ({r['item']}) {r['check']}  {r['detail']}")

OUT.write_text(json.dumps({"total": len(results), "passed": n_pass,
                           "results": results}, indent=2, ensure_ascii=False),
               encoding="utf-8")
print(f"\n-> {OUT}")
sys.exit(0 if n_pass == len(results) else 1)
