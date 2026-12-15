---
name: formula-evidence-reader
description: 面向科研论文公式解析与数学推理的可复核 Skill。读取真实论文材料（文本、PDF 文本层、出版商 XML/MathML 片段或公式目录）后，输出结构化公式 LaTeX、变量表、分步推导、数值核验，并为每条关键结论保留可指回原文的定位（页码/章节/公式编号/来源 ID）与单位、表头、脚注核对结果。适用于题面给定的固定科研案例，强调认得准、讲得清、推得顺、算得回，对缺失信息显式报告 partial 或 insufficient_evidence，绝不猜填。
---

# formula-evidence-reader

## 1. 用途与适用条件

本 Skill 把科研材料中的公式、变量、推导与数值结论整理为可被他人复跑和复核的结构化结果。核心原则：**先定位，再解释，最后核验**。任何不能指回原文的说法都必须标为“推断”或“缺失”。

适用：
- 输入为论文正文/PDF 文本层/出版商 XML 片段/公式目录；
- 任务为公式识别、变量解释、推导拆解或数值复算之一或组合；
- 需要页码、章节、公式编号、来源 ID 级别的证据定位。

不适用：
- 需要图像像素级 OCR 且无文本层，且不允许说明识别不确定（此时必须标注置信度与受限状态）；
- 要求复现原研究完整数据但原文未给数据（报告 insufficient_evidence，不反推、不填 0）。

## 2. 输入

执行时读取（不要从文件名或标签猜测内容）：
- `/input/case.json`：案例标识、任务要求、material 路径、output_contract；
- `/input/task.md`：本题任务说明与约束；
- `environment/resources.yaml`：已提供资源与预装工具；
- 材料：正文文本、PDF（含文本层）、`artifacts/publisher-source.xml`、`artifacts/source-formulas.xml` 等。

若某字段/材料不存在，记录其缺失，不默认填充。

## 3. 输出契约

在 `/app/output/result.json` 写单个 JSON 对象，必须含 `case_id` 与 `output_contract` 声明的全部字段。通用骨架：

```json
{
  "case_id": "<来自 case.json>",
  "status": "success|partial|insufficient_evidence|refused",
  "formulas": [
    {
      "id": "eq1",
      "latex": "...",
      "source": {"file": "...", "locator": "p.3 / Eq.(2) / source-id:...", "quote": "原文片段"},
      "structure_notes": "上下标/括号层级/希腊字母/矩阵分段的核对说明"
    }
  ],
  "variables": [
    {"symbol": "...", "meaning": "...", "unit": "...", "range": "...",
     "definition_type": "stated|inferred|common_knowledge|missing",
     "evidence": {"locator": "...", "quote": "..."}}
  ],
  "derivation": [
    {"step": 1, "statement": "...", "from": ["eq1"], "assumptions": ["..."],
     "bounds": "...", "evidence": {"locator": "..."}}
  ],
  "numeric_check": [
    {"target": "eq1", "inputs": {"s": {"value": 1.2, "unit": "m", "evidence": "..."}},
     "intermediate": ["..."], "result": {"value": null, "unit": "missing"},
     "unit_ok": null, "order_of_magnitude_ok": null,
     "evidence": {"locator": "..."}}
  ],
  "ambiguities": [{"item": "...", "issue": "歧义/缺失/冲突", "handling": "..."}],
  "uncertainty": ["..."],
  "change_records": ["..."]
}
```

字段名以实际 `output_contract` 为准；上方为缺省回退结构。`status` 与 `uncertainty` 必须诚实。

## 4. 主流程（必须按序）

### 步骤 0：读契约与表头/脚注
先读 `case.json` 的 `output_contract`、`task.md` 的任务边界，再看材料每张表的表头、脚注、单位行、公式编号。把“材料声明的字段名、单位、精度、符号约定”抄进工作笔记。**表头/脚注是判断字段含义的唯一依据，不得用常识替代。**

### 步骤 1：抽取公式结构与来源
对每个目标公式：
1. 记录来源定位（文件 + 页码或 source-id + 公式编号）；
2. 还原 LaTeX：逐字符核对上下标、括号层级、希腊字母、矩阵/向量维度、分段函数条件；
3. 在 `structure_notes` 写一句“我核对了什么”，例如“上下标各 1 层，括号 3 层，无合并项”。
禁止凭记忆改写符号；不确定处以 `\?` 占位并在 `ambiguities` 登记。

### 步骤 2：变量表
每个变量必须给出：
- `definition_type`：原文直接定义 = `stated`；由上下文可合理推断 = `inferred`（注明推断依据）；通用常识 = `common_knowledge`（注明“非原文”）；找不到 = `missing`。
- 单位与取值范围：若原文未给，写 `missing`，不要填默认量纲。
- `evidence.locator` 指向首次定义处（页码/段落/公式编号），附短引文。

### 步骤 3：推导分步
把关键推导拆为可检查步骤。每步写清：从哪条公式来（`from`）、用了什么假设/近似/边界条件、适用区间。跨公式引用必须指向已有 `id`。若某步原文未给依据，标 `assumptions: ["unstated"]` 并在 `ambiguities` 说明——不得补写原文没有的中间式。

### 步骤 4：数值核验
仅对“可计算且输入已给”的公式做代入：
- 每个代入值附来源定位与单位；
- 给出中间值与最终值（含单位）；
- 做量纲检查与数量级检查；
- 若量纲不符或数量级异常，报告为发现的问题，而非静默修正原文。
输入缺失时，`numeric_check` 记为不可执行并说明缺哪一项。

### 步骤 5 交叉核验
按第 5 节回读输出，对出现分歧的字段记录原式、代入值与差异位置。

### 步骤 6：汇总与诚实状态
- 全部闭合：`success`；
- 有未闭合项（如缺单位、推导依据缺失）：`partial`；
- 关键对象原文完全未提供（如无公式表示、无可复算数据）：`insufficient_evidence`，并说明缺什么，不回填、不反推。
在 `uncertainty` 与 `change_records` 记录本轮改动与遗留问题，便于增量改进。

## 5. 逐项复核

1. 回读 JSON，逐一匹配输入 case_id 与契约的字段名、类型和枚举。按公式 ID 建索引，拒绝重复 ID、悬空引用和循环推导。
2. 对每个公式回到定位处核对分母边界、负号、括号、上下标、求和限与分段条件。按符号和作用域核对变量表，同符号不同义时分别列出。只有原文定义才可记 stated，并核对引文。
3. 复算前将单位拆成基本量纲，乘法加指数、除法减指数、加减法两项量纲必须相同。若有单位换算，记录系数。检查分母非零、对数真数为正、分段条件成立。缺失输入不得填零。
4. 用未舍入数复算，记录中间值、最终舍入与原文差值。先用题面允差，未给时只报告差值和末位精度，不自行判定一致。不可判定的检查按契约填 null 或缺失标记，列入 ambiguities 并同步更新 status。

## 6. 失败处理

| 情形 | 处置 |
|---|---|
| 图像模糊/无文本层 | 标注识别不确定与受影响字段，status=partial；不臆造 LaTeX。 |
| 公式被截断 | 记录截断位置，仅输出可见部分并注明缺失。 |
| 单位缺失 | 变量表 `unit=missing`，数值核验不做量纲判定，登记 ambiguity。 |
| 符号严重歧义 | 在 `ambiguities` 列出候选解释，选择保守值并说明理由。 |
| 无公式表示/无数据 | status=insufficient_evidence，列出缺失对象，不反推、不填 0。 |
| 权限/路径问题 | 记录实际报错，转人工接管点写进 change_records。 |

## 7. 最小调用示例（示意，非正式结果）

输入（示意）：`case.json` 指定 eq1 与变量 s；材料给出 `s = 1.2 m`，公式 `v = s/t`，`t = 2.0 s`。

示意推导按定义 `v = \frac{s}{t}`，假设 t 非零。代入得 `1.2 m / 2.0 s = 0.60 m/s`。量纲为长度除以时间。若材料没有速度的对照值，只报告计算结果，不宣称已与原文数值吻合。

示意输出（节选，标注为示例）：

```json
{"case_id":"demo","status":"partial","formulas":[{"id":"eq1","latex":"v = \\frac{s}{t}","source":{"locator":"p.2 Eq.(1)","quote":"v = s/t"}}]}
```

以上仅为接口示意，不代表任何正式案例得分。

## 8. 交付验收自查

- [ ] `result.json` 含 `case_id` 与全部契约字段；
- [ ] 每条公式有来源定位与结构核对说明；
- [ ] 每个变量单位/范围/定义类型明确，缺失标注 `missing`；
- [ ] 推导每步有假设与边界条件字段；
- [ ] 数值核验附输入来源、中间值、单位与数量级判定；
- [ ] 第 5 节各项已逐一核对，无法完成的检查列入 ambiguities。
- [ ] 状态与不确定性诚实一致。
