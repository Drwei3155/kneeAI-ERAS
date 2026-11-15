# -*- coding: utf-8 -*-
"""
修正两份中文稿中仍停留在"两例"的表述，使其与英文摘要一致（七例）。

对应英文摘要：
  "Reference data came from seven AddBiomechanics subjects (AB06, AB07, AB09--AB13)."
  "transfer applied it unchanged to the other six (593 trials)"
  "A constant predictor beat it in six of seven."
"""
import shutil
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese")

# 通用替换（两份稿共用）
COMMON = [
    ("该校正可不经重训迁移至第二位受试者",
     "该校正可不经重训迁移至其他受试者",
     "目的：第二位 -> 其他"),
    ("参考数据取自 AddBiomechanics 的两位受试者：AB06（男性，74.8~kg，1.80~m）与 AB07（女性，55~kg，1.65~m）。",
     "参考数据取自 AddBiomechanics 的七位受试者（AB06、AB07、AB09--AB13）。",
     "方法：两位 -> 七位"),
    ("迁移测试把 AB06 训练所得校正原样应用于 AB07（95 个 trial）。",
     "迁移测试把 AB06 训练所得校正原样应用于其余六位受试者（593 个 trial）。",
     "方法：迁移对象"),
    ("一个不含任何波形信息的常数预测器的池化 RMSE（21.75~N·m）低于所有拟合模型。",
     "一个不含任何波形信息的常数预测器的池化 RMSE（21.75~N·m）低于所有拟合模型；在七位受试者中，该常数预测器在其中六位的池化 RMSE 上优于校正输出。",
     "结果：补七例常数预测器"),
]

# 短稿的表引用写法可能不同，单独补一条
CJTER_EXTRA = [
    ("一个不含任何波形信息的常数预测器的池化RMSE（21.75~N·m）低于所有拟合模型。",
     "一个不含任何波形信息的常数预测器的池化RMSE（21.75~N·m）低于所有拟合模型；在七位受试者中，该常数预测器在其中六位的池化RMSE上优于校正输出。",
     "结果：补七例常数预测器（无空格版）"),
]

for name, extra in (("main_Chinese.tex", []), ("main_CJTER.tex", CJTER_EXTRA)):
    p = BASE / name
    if not p.exists():
        print("  [MISS]", name); continue
    shutil.copy2(p, p.with_suffix(".tex.bak_before_seven_absync"))
    t = p.read_text(encoding="utf-8")
    print("=" * 88)
    print(name)
    print("=" * 88)
    for old, new, lab in COMMON + extra:
        n = t.count(old)
        if n == 0:
            print("  [skip] %-30s 未找到" % lab); continue
        t = t.replace(old, new)
        print("  [ OK ] %-30s 替换 %d 处" % (lab, n))
    p.write_text(t, encoding="utf-8")
