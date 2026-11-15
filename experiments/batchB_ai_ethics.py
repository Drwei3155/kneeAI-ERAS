# -*- coding: utf-8 -*-
"""batchB_ai_ethics.py — 写入 Generative AI Statement + 改写 Ethics Statement"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

# 1) Ethics Statement 改写（公开去标识数据 + 原始研究伦理/同意 + 二次分析豁免）
old_eth = ("This study used publicly available, de-identified benchmark data (AddBiomechanics "
           "\\citep{werling2023addbiomechanics} and the Camargo dataset \\citep{camargo2021comprehensive}). "
           "No human participants were recruited, no clinical data were collected, and no interventions were "
           "performed. Ethical approval and informed consent were therefore not required, in accordance with the "
           "institutional policy of the corresponding author's institution and the guidelines of the Declaration of Helsinki.")
new_eth = ("The data analysed here are de-identified, publicly available motion-capture data distributed by "
           "AddBiomechanics \\citep{werling2023addbiomechanics}, which includes the Camargo et al.\\ dataset "
           "\\citep{camargo2021comprehensive}. The data were collected under the original studies' ethics approvals "
           "and shared in de-identified form for open research use. This secondary analysis involved no participant "
           "recruitment, no intervention, and no identifiable human data; in accordance with the policy of the "
           "corresponding author's institution, ethical approval and additional informed consent were therefore not required.")
print("ethics:", t.count(old_eth))
assert t.count(old_eth) == 1
t = t.replace(old_eth, new_eth)

# 2) Acknowledgements 增加 AI 披露句
old_ack = ("The authors also acknowledge the open-source biomechanics community for developing and maintaining "
           "OpenSim and related tools that underpin the reference analyses.")
new_ack = (old_ack + " The authors acknowledge the use of DeepSeek-V4.1 (DeepSeek) for English-language polishing; "
           "the authors are solely responsible for the content of the manuscript.")
print("ack:", t.count(old_ack))
assert t.count(old_ack) == 1
t = t.replace(old_ack, new_ack)

# 3) 新增 Generative AI Statement（放在 Data Availability 之前）
old_da = "\\section*{Data Availability Statement}"
new_ai = ("\\section*{Generative AI Statement}\n\n"
          "The authors used DeepSeek-V4.1 (DeepSeek, accessed through the DeepSeek API) for English-language "
          "polishing of the manuscript text. No generative AI was used to generate, analyse, or interpret the data, "
          "and all figures were generated programmatically from the analysed data. The authors reviewed and take "
          "full responsibility for the content of the manuscript.\n\n"
          "\\section*{Data Availability Statement}")
print("data-avail:", t.count(old_da))
assert t.count(old_da) == 1
t = t.replace(old_da, new_ai)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("main.tex updated")
