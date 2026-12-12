---
name: literature-screening-ranking
description: "Use this skill when the user provides a research question plus a batch of candidate papers and asks for per-paper relevance screening, inclusion/exclusion or pending labels, duplicate/version merging, explainable priority ranking, or a reviewable evidence record. 触发场景：文献筛选、候选文献排序、逐条相关性判断、题名命中但对象不匹配、关键文献前置、预印本与正式版去重、冲突裁定、人工复核优先级。输出单个 result.json，含 case_id、全量记录、排序、来源定位、状态与不确定性。不用于实时数据库检索、全文系统综述、论文写作或预生成答案。"
agent_created: true
version: 4.0.0
---

# 文献筛选与智能排序（v4 · 聚焦版）

## 一句话原则

**案例自带标注标准永远优先于本 Skill 的默认规则。** 默认规则只是案例没给标准时的兜底，不是要强加给评委的答案。本 Skill 只聚焦一个问题：把题名命中但实质不匹配的噪声排除，把真正相关的文献放到用户会先看的位置，并让每条决定可被他人复核。

## 何时用 / 边界

输入是 `/input/case.json` 与 `/input/task.md`，候选集是有限快照，不是实时检索。只做四件事：逐条相关性判断、分层筛选、去噪与版本合并、可解释排序。不做数据库接入、全文综述、论文写作、预制答案。

质量只看三件事：标签是否与案例标注标准一致、关键文献是否进入优先复核区、每条决定是否可独立复核。

## 工作流（一条主线，直接产出）

1. **先落盘骨架**：读输入后立刻在 `/app/output/result.json` 写全量骨架——每个候选 id 一条、`decision=pending`、`status=partial`、真实 `case_id`。之后逐步覆盖。预算耗尽时磁盘上仍是全量诚实的部分结果。
2. **锁定标准与契约**：在 case/task 中找 `annotation_guideline`、`relevance_criteria`、纳排条件、`label_definitions`、`rubric`、中文「标注/纳入/排除/标准」。找到就用它覆盖本 Skill 默认规则，原文连同 `source_locator` 写入 `assumptions`；案例自有标签（如 `direct/indirect/unrelated`）原值写入 `relevance_level`。找不到才用默认规则并注明。逐字镜像 `output_contract` 的全部字段（字段列表 / JSON Schema `properties` / 示例对象三种形态），缺失写 `null`，不臆造。
3. **逐条判定**（规则见下节）：对每条工作单元写判定 + 一句引用摘要片段的依据 + 来源定位 + 置信度。
4. **去重 → 排序 → 覆盖更新 result.json**：完成后核对所有原始 id 都在、排名无重复工作单元、契约字段齐全。

## 判定规则

- **词面诱饵检测（本题核心）**：先判定题名是否命中查询关键词。若命中，但摘要中的研究对象、人群、设计、结局均不匹配 → `exclude`，`research_question_fit<=1`，并写三段式理由：「题名命中词：X；摘要证据：Y；结论：词面命中、实质不匹配」。反向也成立：题名未命中但摘要实质匹配，不得压低。
- 每条候选问三个问题：对象/人群匹配？方法/设计匹配？结局/时间匹配？逐项给 0–2 分并写依据。案例给了维度或阈值，一律用案例的。
- 三层决策 `include`/`pending`/`exclude`；证据角色 `core_evidence`/`method_reference`/`background`。缺摘要或关键信息写 `null` + 「未提供」，`evidence_fit=0`，进 `pending` 并写入 `uncertainty`。
- 硬排除：对象或人群错配、设计不适用、时间越界、仅题名命中、结局错配。命中即 `exclude` 并写明编号。
- 低置信度或证据冲突：`pending` + `conflict_flag=1` + `uncertainty` 写双方，不自行裁定。
- 合成夹具（如 `search09` 的重复导出/冲突意见）标 `fixture=true`，按输入夹具处理，不当作预期答案，也不忽略。

## 去重与排序

- 工作单元键：规范化 DOI → arXiv/数据库基础 ID → 规范化题名 + 第一作者 + 年份。同一 ID 多版本合并，预印本↔正式版配对，`preferred_citation` 指向正式版。**召回护栏**：合并只减少排名中的重复展示，所有原始 id 必须留在 `member_ids`。同一研究的不同结果论文不因题名相近而合并；低置信度配对进 `needs_review`，不静默合并。
- 分数 `score = 2*RQ + 1*pop + 2*method + 1*evidence + 1*time - 2*conflict`，案例给了评分口径就用案例的，并在 `ranking_rules` 注明来源。
- 排序键：`include > pending > exclude` → `score` 降序 → `evidence_fit` 降序 → 年份降序 → 规范化题名升序 → 原始顺序升序。同分写 `tie_break_reason`。`core_evidence` 不得排在 `pending`/`exclude` 之后。任务给了 k，则前 k 条标 `priority_zone=review_first`，其余 `later`；未给则前 20%（至少 1 条）。

## 异常处理

| 情形 | 处理 |
|---|---|
| 候选集为空 | `completed_empty`，不补造 |
| 摘要/年份缺失 | 写 `null` +「未提供」，`pending`，进 `uncertainty` |
| 标注标准冲突 | 不自行裁定，`pending` + `conflict_flag=1` + 写双方 |
| 大量同分 | 严格按排序键，逐条写 `tie_break_reason` |
| 接口/权限异常 | 记录 `failed`/`partial` 与具体环节，不猜数据 |
| 预算接近上限 | 保留全量 `partial` 骨架，优先全量与证据，再改进排序 |

## result.json 必备内容

`case_id`（取自输入）+ `output_contract` 全部字段 + `records[]`（每条含 id、判定、依据、来源定位、置信度、证据角色）+ `ranking[]`（rank、work_unit_id、decision、score、tie_break_reason、priority_zone）+ `status` + `assumptions` + `evidence_log[]` + `dedup_summary` + `input_summary` + `ranking_rules` + `uncertainty[]` + `change_record[]`。`evidence_log` 至少记录：读输入、案例标准、契约、候选路径、早落盘、去重、判定、排序、校验。

## 纪律

不联网、不调用外部文献库；不凭记忆生成题录、DOI、作者、年份或分数；不把模型推断写成作者结论；不提交预制答案。遵守 64 请求 / 900 秒 / 16384 tokens 预算。

## 随包资源（可选，运行时不强制加载）

`references/decision-card.md`：精简判定卡与边界案例。`scripts/`、`assets/`、`examples/synthetic/`：构建/校验脚本、字段模板与合成示例（非官方案例）。需要更多边界案例或批量构建时再参考；本 Skill 主流程不依赖它们。
