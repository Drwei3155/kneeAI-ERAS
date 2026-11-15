# -*- coding: utf-8 -*-
"""第 3 步：把本轮改动写入字数方案文档与核验台账。"""
import datetime
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
PLAN = MF / "字数压缩方案.md"
LEDGER = MF / "修订台账_七例复现.md"

STAMP = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

APPEND_PLAN = f"""

---

## 九、七例复现给字数带来的变化（{STAMP}）

本轮把受试者从 2 例扩展到 7 例，并修正了四处口径问题。字数变化如下：

| 阶段 | 正文词数 | 说明 |
|---|---|---|
| 本轮开始前 | 11,855 | 上一轮定稿值 |
| 加截断披露 | 11,910 | +57（−93.5 N·m 截断说明） |
| 加 S10 主文衔接 | 11,969 | +66（指向补充材料 S10） |
| 压缩重复表述 | 11,903 | −75（跨被试段镜像句 −40、§4.2 重复数字 −35） |
| 摘要/结论七例化 | 11,926 | +45（摘要 +22、结论 +23） |

**结论**：正文 11,926 / 12,000（余量 74 词）；摘要 350 / 350（正好达上限）。

七例的完整表格放在补充材料 S10（628 词），主文只用 66 词点出三条结论并引用，
这是在 12,000 词上限下承载新增证据的可行方案。若后续还需要空间，优先压缩
§4.6（约 650 词）与 Introduction 末段。
"""

ENTRY = f"""# 修订台账：七例复现与口径修正

生成时间：{STAMP}

## 一、数据层面

| 项目 | 结果 |
|---|---|
| 新受试者 | AB09、AB10、AB11、AB12、AB13（5 例） |
| 数据来源 | AddBiomechanics 归档 `train/No_Arm/Camargo2021_Formatted_No_Arm/` |
| 获取方式 | HTTP Range 从 417.7 GB zip 精确取单文件（AB10 走归档，其余来自用户 Google Drive） |
| 活动确认 | 逐 split 读头部：split0 = `levelground_cw`、split1 = `levelground_ccw` |
| 提取结果 | AB09 120、AB10 87、AB11 97、AB12 94、AB13 100 个可用 trial（peak < 150 N·m 过滤后） |
| 人口学 | 由 b3d 头部读取真实值（此前假设"男/28"）：AB09 女 21、AB10 男 22、AB11 男 21、AB12 男 24、AB13 男 19 |

## 二、分析自校验

| 检查 | 结果 |
|---|---|
| AB06 复现（19 项锚点） | **全部通过**，容差 0.5% |
| pooled RMSE | 期望 24.533 → 实测 24.5331（0.000%） |
| mean ICC(2,1) | 期望 0.144 → 实测 0.1436（0.278%） |
| true pooled r | 期望 0.1358 → 实测 0.1358（0.000%） |
| 常数预测器 | 期望 21.75 → 实测 21.7542（0.019%） |
| trial / 帧数 | 97 / 49,002（精确） |
| AB07 独立复核（10 项） | **全部通过** |

## 三、稿件修正（英文稿）

| # | 位置 | 原 | 改后 | 依据 |
|---|---|---|---|---|
| 1 | Table 2 r 行标签 | `pooled frame level` | `mean of per-trial` | `final_analysis.json` 的 `pearson_r_mean = 0.2264` |
| 2 | Table 2 AB07 pooled | 30.91 / 19.51 | **31.57 / 17.80** | 独立计算，同 95 trials / 56,297 frames |
| 3 | §4.2 正文 | `pooled RMSE` (53.22→26.78) | `mean per-trial RMSE` | 同上 |
| 4 | 跨被试段 | `Pooled frame-level RMSE` (30.91) | `Mean per-trial RMSE` | 同上 |
| 5 | 结果段 | 无截断说明 | 补披露 clip 在 −93.5 N·m、7.3% 帧饱和、pooled 21.91→24.53 | 引擎实现 |
| 6 | 补充材料 | 无 | 新增 S10（七例完整表 + 三结论 + 例外 + 两口径说明） | 本轮分析 |
| 7 | 摘要 / 结论 | "两例" | "七例" + 常数预测器 6/7 | 本轮分析 |

## 四、自查发现并改正的自身错误

| 错误 | 原写 | 实际 | 发现方式 |
|---|---|---|---|
| S10 平均 RMSE 降幅 | 41.4% | **51.7%** | 逐例重算降幅后取均值 |
| 主文新增受试者 trial 数 | 595 | **498** | 595 是提取总数，未过滤 peak<150 |
| 摘要词数 | 370（超限） | 350 | 编译后字数测量 |

## 五、中文稿同步

`main_Chinese.tex` 与 `main_CJTER.tex` 存在**同源的四类错误**，已同步修正：
池化帧级 RMSE 的 AB07 列、r 行标签、正文重复从句、讨论段 r 口径。

## 六、本轮结束时的状态

```
编译      5 份全绿：33 / 3 / 6 / 33 / 22 页，0 错误 0 未定义引用
核验套件   13/13 PASS，93 条论断全过，失败脚本 0
正文      11,926 / 12,000（余量 74）
摘要        350 / 350
阻塞项    17（全部为 git / Zenodo 链，需用户账号）
参考文献   50 条未变（本轮未新增引用；S10 改为文字致谢数据来源以避免未验证引用）
```

## 七、仍未解决的事项

1. **AB10 的年龄/性别**已从头部读取，但 `all_splits_summary.csv` 的 `age` 列仍为 −1
   （提取脚本未写回）。评估脚本用 `TRUE_DEMOGRAPHICS` 表覆盖，但**提取脚本本身
   应修正**，否则未来重跑会再次丢失。
2. **AB07 的人体测量来源**：`FALLBACK_DEMOGRAPHICS` 用论文记载值（55 kg / 1.65 m
   / 女），因归档中无 `subject_info.json`。
3. **0.2% 与头条 RMSE 分属两条管线**的问题已披露，但若审稿人仍认为表述含糊，
   可考虑把消融数字移入补充材料，主文只报引擎口径。
"""

PLAN.write_text((PLAN.read_text(encoding="utf-8") if PLAN.exists() else "") + APPEND_PLAN,
                encoding="utf-8")
LEDGER.write_text(ENTRY, encoding="utf-8")
print("appended to:", PLAN)
print("wrote ledger:", LEDGER)
print("ledger chars:", len(ENTRY))
