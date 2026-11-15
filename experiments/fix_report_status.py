# -*- coding: utf-8 -*-
"""fix_report_status.py — 报告状态同步：锚点已核实"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全面审校报告.md"
t = io.open(P, encoding="utf-8").read()

reps = [
    ("本轮修正 6 处口径问题；**剩 1 项需你确认**（Liu 2025 的 2.39 N·m/kg 锚点）。",
     "本轮修正 6 处口径问题；**Liu 2025 的 2.39 N·m/kg 锚点已核实**（见 §1.3）。"),
    ("| Liu 2025 | n=2,208、五个年龄组、60/180°/s | 摘要 + 期刊页 | ✅；2.39 锚点待全文 |",
     "| Liu 2025 | n=2,208、五个年龄组、60/180°/s；2.39 锚点 | 摘要 + 期刊页 + 补充表 S1 | ✅（20–29: 2.506；30–39: 2.274；等权 2.39） |"),
    ("2. **确认 Liu 2025 的 2.39 N·m/kg**（见 §1.3）。若不符，Tier 3 的 P95.4 与摘要中的\"P95.4\"要一起改。",
     "2. ~~确认 Liu 2025 的 2.39 N·m/kg~~ ✅ **已核实**（见 §1.3）：2.39 为 20–29（2.506）与 30–39（2.274）的等权平均；Methods 已写明来历，P95.4 不变。"),
]
for old, new in reps:
    c = t.count(old)
    print(c, old[:40])
    assert c == 1
    t = t.replace(old, new)
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
