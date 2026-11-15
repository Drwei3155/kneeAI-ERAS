# -*- coding: utf-8 -*-
"""batchB_ai_ethics2.py — 按审图结果更新 AI 声明；按“无豁免号”改写伦理声明"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

# 1) Generative AI Statement 更新（AI 辅助绘图代码；图为 Matplotlib 程序化渲染）
old = ("The authors used DeepSeek-V4.1 (DeepSeek, accessed through the DeepSeek API) for English-language "
       "polishing of the manuscript text. No generative AI was used to generate, analyse, or interpret the data, "
       "and all figures were generated programmatically from the analysed data. The authors reviewed and take "
       "full responsibility for the content of the manuscript.")
new = ("The authors used DeepSeek-V4.1 (DeepSeek, accessed through the DeepSeek API) for English-language "
       "polishing of the manuscript text and for assistance in preparing the Python/Matplotlib plotting code. "
       "All figures were rendered programmatically with Python (Matplotlib v3.7.5) from the analysed data; "
       "no generative image model was used to create or edit any figure, and no generative AI was used to "
       "generate, analyse, or interpret the scientific data. The authors reviewed and take full responsibility "
       "for the content of the manuscript.")
print("AI:", t.count(old))
assert t.count(old) == 1
t = t.replace(old, new)

# 2) Acknowledgements 披露句同步
old2 = ("The authors acknowledge the use of DeepSeek-V4.1 (DeepSeek) for English-language polishing; "
        "the authors are solely responsible for the content of the manuscript.")
new2 = ("The authors acknowledge the use of DeepSeek-V4.1 (DeepSeek) for English-language polishing and "
        "plotting-code assistance; the authors are solely responsible for the content of the manuscript.")
print("ACK:", t.count(old2))
assert t.count(old2) == 1
t = t.replace(old2, new2)

# 3) Ethics Statement：去掉未核实的原始研究同意表述；按无豁免号改写
old3 = ("The data analysed here are de-identified, publicly available motion-capture data distributed by "
        "AddBiomechanics \\citep{werling2023addbiomechanics}, which includes the Camargo et al.\\ dataset "
        "\\citep{camargo2021comprehensive}. The data were collected under the original studies' ethics approvals "
        "and shared in de-identified form for open research use. This secondary analysis involved no participant "
        "recruitment, no intervention, and no identifiable human data; in accordance with the policy of the "
        "corresponding author's institution, ethical approval and additional informed consent were therefore not required.")
new3 = ("The data analysed here are de-identified, publicly available motion-capture data distributed by "
        "AddBiomechanics \\citep{werling2023addbiomechanics}, which includes the Camargo et al.\\ dataset "
        "\\citep{camargo2021comprehensive}. These data are distributed for open research use in de-identified form. "
        "This secondary analysis involved no participant recruitment, no intervention, and no identifiable human "
        "data; under the policy of the corresponding author's institution (Foshan Sanshui District People's Hospital), "
        "ethical approval and additional informed consent were not required, and no separate approval number was "
        "required for this exempt secondary analysis.")
print("ETH:", t.count(old3))
assert t.count(old3) == 1
t = t.replace(old3, new3)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("main.tex updated")
