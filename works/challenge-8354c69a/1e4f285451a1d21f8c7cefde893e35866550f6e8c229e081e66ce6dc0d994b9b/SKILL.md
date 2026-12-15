---
name: experiment-anomaly-explainer
description: 将实验读数/曲线/日志解释为可复核的五段结论（趋势、异常点、原因候选、复核步骤、后续实验）。输入 case.json 或工作簿/日志，输出带数据定位符与阈值的 result.json。适用于单/多指标数值数据与仿真误差分析；不适用于无原始数据的口头结论或需湿实验操作的高风险场景。
---

# 实验结果解释与异常分析 Skill

## 1. 用途与适用边界

把一个“科研人员手上有一批读数/曲线/日志，需要回答说明了什么、哪里异常、为什么、下一步查什么”的请求，转成五段可检查结论。

适用：
- 表格读数（CSV/TSV/XLSX 读出的纯文本表）、曲线多指标、批次/通道/孔位/时间点等维度。
- 数值仿真或物理测量的误差分析（低风险、非生物）。

不适用（须在输出 status 中标注 not_applicable 并说明缺什么）：
- 只有结论、没有原始数据行或字段的请求。
- 涉及生物样本操作、需要真实湿实验执行的方案。
- 需要密钥、外部上传或删除文件的操作。

## 2. 输入

优先读取 `/input/case.json`（若不存在，读 `/input/task.md` 与目录下实际数据文件；不假设标签含义，实际读取文件）。

case.json 期望字段（缺失不编造，记录在 uncertainty）：
- `case_id`：字符串。
- `objective`：研究目标一句话。
- `data_files`：数据文件路径列表。
- `units`：字段到单位映射。
- `controls`：对照定义（组名/维度值）。
- `replicates`：重复维度说明。
- `thresholds`：已有判定阈值（可缺）。
- `output_contract`：必须回填的字段名列表。

若为 XLSX/MAT/PDF 等二进制，先转成文本表并记录转换命令与来源，不臆测表内数值。

## 3. 主流程（六步）

**Step 0 建档**：在 `/app/work` 建 `provenance.md`，记录：读取了哪些实际文件、工具版本、转换命令、字段与单位、缺口清单。

**Step 1 变量与对照**：从 objective 抽出可检验问题；列出自变量、因变量、对照、重复维度、参数范围。对照缺失→标记 `control_missing`，不默认用均值代替对照。

**Step 2 数据规整**：统一单位（记录换算系数与来源）；标记缺失/超量程/饱和点（超量程值不参与拟合，但保留行号）。同一对象跨批次/通道的归属必须先核对键字段，避免张冠李戴。

**Step 3 趋势**：按对象分组，给出区间、拟合方式（如最小二乘线性/分段均值）、拐点位置与偏离幅度及单位。入参不足时降级为“区间均值对比”并注明。

**Step 4 异常点**：对每个对象计算与同组对照/重复的偏离（绝对差、相对差、稳健 z 值如中位数+MAD）。
- 阈值规则：优先用输入 `thresholds`；否则用“稳健 z 绝对值 > 3 且相对偏离 > 该组重复离散度的 2 倍”作为候选，明确标注这是本 Skill 的默认候选规则、需专家确认。
- 每条异常必须写 `locator`（文件、字段、行号或键值）与 `threshold_used` 及来源（输入/默认）。

**Step 5 原因候选排序**：按可检验性排序（可被现有数据直接支持 > 需补对照 > 仅机理推测）。每条写支持证据、排除证据、误把相关当因果的风险。不给单一未排除机理结论。

**Step 6 复核与后续实验**：
- 复核步骤必须可被第二人执行：回查具体文件与字段行号、核对批次/设备日志、加做平行重复或空白对照。禁止“检查数据质量”这类空话。
- 后续实验写清改动变量、采样加密点、重复数、参数范围与判读标准。
- 风险与确认项：设备可用性、单位一致性、阈值合理性等未确认项单列，不写成既定事实。

## 4. 输出契约

在 `/app/output/result.json` 写单个 JSON，至少含：

```json
{
  "case_id": "...",
  "status": "complete|partial|not_applicable|failed",
  "trend": [{"object":"","interval":"","method":"","direction":"","inflection":"","magnitude":"","locator":""}],
  "anomalies": [{"object":"","dimension":"","value":0,"deviation":"","threshold_used":"","threshold_source":"input|default","locator":""}],
  "causes": [{"candidate":"","rank_basis":"","support":"","exclude":"","causality_risk":""}],
  "rechecks": [{"action":"","target_locator":"","expected_signal":"","owner_note":""}],
  "next_experiments": [{"change":"","replicates":"","parameter_range":"","acceptance":""}],
  "assumptions": [],
  "uncertainty": [],
  "confirmations": [],
  "provenance": ["..."],
  "change_log": []
}
```
原 `output_contract` 字段名须逐一出现，可嵌套在以上结构中并在 `provenance` 注明映射；缺字段标 null 并写原因，不编造。

status 规则：五段齐全且定位符可复算→complete；有段缺失或降级→partial 并写 limits；输入不足→not_applicable；运行错误→failed 并保留已完成部分。

## 5. 阈值与证据边界

- 所有数值结论须给单位；单位阿议→写清采用的换算与不确定性，不静默统一。
- 默认阈值只是候选，不得当作金标准；专家确认项单列。
- 未解释的部分（如无法归因的残余散点）要显式列出，不隐藏。
- 不提供高风险实验操作；后续实验只写低风险数值仿真或常规测量改动。

## 6. 异常处置

| 情况 | 处置 |
|-|-|
| 数据文件缺失 | status=partial/not_applicable，列出缺失路径，其余段照做 |
| 单位不一致 | 记录换算系数与来源，标注 uncertainty |
| 重复数不足 | 不计算稳健 z，改区间均值对比并标降级 |
| 对照缺失 | 标 control_missing，不默认引用 |
| 读数超量程/饱和 | 保留行号、排除拟合、列入 anomalies 或 data_issue |
| 结论互相冲突 | 两个都列，写支持/排除证据与需补数据 |
| 运行失败 | 先保留已写出的 partial 结果，再写 failed 原因 |

## 7. 最小调用示例（示例，非正式结果）

输入（示意）：CSV 含 `t,metric,group,replicate`，group 有 control 与 treated，treated 在第 5 点读数骤降。

调用：读取 case.json→按 group 分组→线性拟合前 4 点后 4 点→对每个对象算中位数+MAD 稳健 z。

示意输出（示例，非实测）：

```json
{"case_id":"demo","status":"partial","trend":[{"object":"treated","interval":"t=0..4","method":"linear_fit","direction":"下降","inflection":"t=4","magnitude":"-12.3 unit","locator":"demo.csv:metric,row 9"}],"anomalies":[{"object":"treated","dimension":"time","value":5,"deviation":"相对对照 -18%","threshold_used":"|z|>3 且 >2×重复离散","threshold_source":"default","locator":"demo.csv:metric,row 9"}],"causes":[],"rechecks":[{"action":"回查 row 9 原始记录与设备日志","target_locator":"demo.csv:metric,row 9","expected_signal":"是否为记录错误或真实跳变","owner_note":"需第二人核对"}],"next_experiments":[],"assumptions":["线性拟合适用于前 4 点"],"uncertainty":["阈值来源为默认候选"],"confirmations":["阈值需专家确认"],"provenance":["demo.csv 实读"],"change_log":[]}
```

## 8. 自查清单（交付前）

- [ ] 五段齐全或明确降级理由。
- [ ] 每条结论有 locator（文件+字段+行/键）。
- [ ] 阈值来源标注 input/default。
- [ ] 单位与换算来源写明。
- [ ] 未解释部分与确认项单列。
- [ ] result.json 字段闭合、case_id 存在、status 与实际一致。
