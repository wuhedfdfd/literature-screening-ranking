# 相关性判定与分层标签（可复核口径）

本文件是 `SKILL.md` 第 3.3 步的详细规则。所有判定必须落到输入文件的具体字段或摘要片段，不得凭题名词面或模型记忆。

## 0. 标准优先级（先读这一节）

1. `case.json` / `task.md` 自带的 `annotation_guideline`、`relevance_criteria`、`label_definitions`、纳排条件、时间窗、人群/方法限定——**最高优先级**，原文照抄进 `assumptions`。
2. 案例自带的自有标签（如 `direct/indirect/unrelated`、直接相关/间接相关/不相关）——逐条输出原值到 `relevance_level`，再映射到三层决策。
3. 本文件第 1–4 节——**仅在案例未给标准时使用**，作为兜底口径。
4. 任何冲突都以案例标准为准，并在 `assumptions` 写明“覆盖了 Skill 默认口径的哪一项”。

## 1. 六维判定（兜底口径）

对每个工作单元填写下表。取值只能是 `0`、`1`、`2`；`conflict_flag` 取 `0` 或 `1`。

| 维度 | 0 | 1 | 2 |
|---|---|---|---|
| `research_question_fit` | 研究对象或问题与任务无关 | 只覆盖背景、方法或相邻问题 | 研究对象、核心问题与任务直接对应 |
| `population_fit` | 人群/样本/材料明显错配 | 未说明或无法判断 | 与任务限定一致 |
| `method_fit` | 研究设计或证据类型明显不适用 | 方法相邻但证据强度有限 | 方法/设计直接适用 |
| `evidence_fit` | 仅题录或没有可用摘要 | 有摘要且含可定位的主张 | 读到指定章节/表格/图并给出定位 |
| `time_fit` | 超出任务时间范围 | 年份缺失或无法判断 | 在任务时间范围内 |
| `conflict_flag` | 无冲突 | 存在标注分歧、版本冲突、夹具冲突或元数据冲突 | — |

`section` 证据层级只有在真正读取到输入提供的章节文本时才能使用；PDF 未实际解析时只能写 `metadata_only` 或 `abstract`。

## 2. 决策层与标签映射

| 决策 | 判定条件（全部满足） |
|---|---|
| `include` | `research_question_fit=2`；无硬排除；`conflict_flag=0`；若 `population_fit=0` 或 `method_fit=0` 则不得进入 `include` |
| `pending` | 关键信息缺失（`population_fit=1` 或 `time_fit=1` 或 `evidence_fit=0`），或 `conflict_flag=1`，或分数处于边界区 |
| `exclude` | 命中任一硬排除条件，或 `research_question_fit=0` |

边界区（兜底）：`score` 为 5 或 6 且未命中硬排除时一律 `pending`，把最终纳入权留给人工复核。

案例自有标签映射（同时保留原值）：`direct/直接相关 → include`、`indirect/间接相关 → pending`、`unrelated/不相关 → exclude`。若案例未给标签体系，则 `relevance_level` 写 `null`，不要臆造。

## 3. 证据角色与优先区

| 角色 | 条件 |
|---|---|
| `core_evidence` | `include` 且 `research_question_fit=2` 且 `population_fit=2` 且 `method_fit>=1` |
| `method_reference` | `include` 但 `population_fit<2`，或主要价值在研究设计/指标/算法 |
| `background` | `research_question_fit=1`，用于背景或边界说明，不参与核心证据计数 |
| `none` | `exclude`，不赋予证据角色 |

| 字段 | 规则 |
|---|---|
| `priority_zone` | 任务给 k 则前 k 为 `review_first`，其余 `later`；未给 k 则前 20%（至少 1 条）为 `review_first`。`include` 不得排在 `pending`/`exclude` 之后 |
| `review_queue` | 需要人工裁决的条目为 `true`，并写 `review_reason`（标注冲突 / 低置信度去重 / 摘要缺失 / 边界分数） |

## 4. 词面诱饵检测（本题核心失效模式）

逐条执行三步，缺一不可：

1. 从研究问题/查询中列出关键词（对象、人群、方法、结局各取最能判别的 1–2 个）。
2. 检查题名命中了哪些词；再检查摘要/元数据是否提供了**对象、人群、设计、结局**四类中的至少两类匹配证据。
3. 若“题名命中 ≥1 词”但“摘要证据 ≤1 类”，判 `research_question_fit<=1` 并命中 E5，`rationale` 写成固定句式：
   `题名命中词：<词>；摘要证据：<逐字片段或"无">；结论：词面命中、实质不匹配 -> 排除/待定`。

反向同样成立：题名不含关键词但摘要与对象/方法/结局高度匹配时，不得因题名而压低 `research_question_fit`；在 `rationale` 写明“题名未命中但摘要实质匹配”。

## 5. 硬排除条件（命中即 `exclude`，写明编号）

- **E1 对象错配**：研究对象、物种、材料、疾病、场景与任务限定不符。
- **E2 人群/样本错配**：人群、样本来源或数据规模明显不在任务范围。
- **E3 设计不适用**：综述、评论、新闻、定理证明或纯方法论文在任务明确只要原始实证研究时排除。
- **E4 时间越界**：年份早于任务下限或晚于任务上限。
- **E5 词面命中**：仅题名含关键词，摘要或元数据不支持相关性（按第 4 节取证）。
- **E6 结局/指标错配**：研究结局或评价指标不是任务关注的指标。

排除理由必须写成：`命中 E<n>：<输入字段/摘要片段> -> 结论`。案例自带排除条件以案例编号/原文为准。

## 6. 边界案例约定

- **综述 vs 原始研究**：任务未指定类型时，综述标 `background` 或 `method_reference`，不与原始研究争夺 `core_evidence`；指定原始研究时按 E3 排除。
- **预印本 vs 正式版**：合并为一个工作单元；正式版为 `preferred_citation`，预印本标注“未经同行评审”，不重复计入排名。
- **同一研究多篇报道**：问题/样本/方法一致则合并并保留 `variant_count`；样本或结局不同则保留多个工作单元。
- **题录冲突**：保留原始值与核对来源，写 `unverified`，进 `pending` 与 `uncertainty`；查不到不等于不存在。
- **合成夹具**：题目明确标注的合成重复/冲突输入（如 `search09`）标 `fixture=true`，合并并记录冲突来源，不视为标准答案，也不忽略。
- **大量同分**：按 `SKILL.md` 3.4 平局规则处理，在 `ranking_rules` 声明，不随机打乱。

## 7. 逐条理由模板

```json
{
  "work_unit_id": "WU-003",
  "decision": "pending",
  "relevance_level": "indirect",
  "evidence_role": "method_reference",
  "priority_zone": "later",
  "review_queue": true,
  "review_reason": "标注冲突",
  "scores": {
    "research_question_fit": 1,
    "population_fit": 1,
    "method_fit": 2,
    "evidence_fit": 1,
    "time_fit": 2,
    "conflict_flag": 1
  },
  "score": 7,
  "rationale": "命中边界规则：摘要第 1-2 句提供匹配的评价方法，但研究对象未说明；与 WU-007 为同一研究的预印本/正式版冲突，按冲突规则升级人工复核。",
  "evidence_quote": "<逐字摘自输入摘要或题录的片段>",
  "source_locator": "case.json:candidates[6].abstract:sentence[1-2]",
  "confidence": "medium"
}
```

`evidence_quote` 必须是输入中的逐字片段；没有可用文本时写 `null` 并把 `evidence_fit` 设为 0。
