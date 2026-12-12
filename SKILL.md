---
name: literature-screening-ranking
description: "Use this skill when the user provides a research question plus a batch of candidate papers and asks for per-paper relevance screening, inclusion/exclusion or pending labeling, duplicate/version merging, explainable priority ranking, or a reviewable evidence record. 触发场景：文献筛选、候选文献排序、逐条相关性判断、三层标签（保留/待定/排除）、核心证据/方法参考/背景分层、预印本与正式版去重、冲突裁定、人工复核优先级。输出 result.json，含 case_id、全量记录、排序、来源定位、置信度、状态与变更记录。不用于实时数据库检索、全文系统综述、论文写作或预生成答案。"
agent_created: true
version: 2.0.0
---

# 文献筛选与智能排序（v2）

## 0. 一句话原则

**案例自带的标注标准永远优先于本 Skill 的默认口径。** 本 Skill 的默认六维/权重只是“案例没给标准时的兜底”，不是要强加给评委的答案。

## 1. 触发与边界

在收到“研究问题 + 候选文献集合 + 任务说明”时使用。典型输入是评测环境提供的 `/input/case.json` 与 `/input/task.md`，候选集是**有限快照**，不是实时检索结果。

本 Skill 只做四件事：逐条相关性判断、分层筛选、去噪与版本合并、可解释排序，并把每条决定写成他人可复核的证据记录。不做底层数据库接入、全文精读式系统综述、综述正文写作、预生成答案。

判断质量只看三件事：标签是否与**案例标注标准**一致、关键文献是否进入用户真正会看的位置、每条决定是否可独立复核。交付物是**顺序 + 依据 + 状态 + 不确定性 + 变更记录**，不是“看起来合理的顺序”。

## 2. 运行前必须完成的操作（按顺序）

1. **先落盘骨架，再精修。** 读完输入后立刻在 `/app/output/result.json` 写一份完整骨架：全部候选 id 各一条记录、初始 `decision=pending`、`status=partial`、真实 `case_id`。之后每步覆盖更新。预算耗尽或被中断时，磁盘上仍是一份“全量、诚实、可复核”的部分结果，而不是空文件。
2. 读取 `/input/case.json` 与 `/input/task.md`，以实际文件内容为唯一事实来源。不得根据领域标签或模型记忆补造题录、摘要、年份、DOI、作者或结论。
3. **提取案例自带标准（关键步骤）**。在 `case.json` / `task.md` 中依次寻找：`annotation_guideline`、`relevance_criteria`、`label_definitions`、`inclusion_criteria`、`exclusion_criteria`、`whiteboard`、`rubric`、`grading`、`evaluation`、`标准`、`标注`、`纳入`、`排除`、`相关`。找到后：
   - 把原文写入 `assumptions` 的 `case_standard` 条目，并记 `source_locator`；
   - **用案例的定义覆盖本 Skill 的默认六维阈值、硬排除编号与边界区**（冲突时案例优先）；
   - 若案例使用 `direct/indirect/unrelated`（直接相关/间接相关/不相关）等自有标签，逐条输出 `relevance_level` 原值，再映射到 `include/pending/exclude`；
   - 若案例给出 k、时间窗、人群/方法限定，全部按原文执行。
   - 找不到时，才使用本 Skill 默认值，并在 `assumptions` 写明“案例未提供标注标准，使用 Skill 默认口径”。
4. 定位 `output_contract`：可能是字段列表、JSON Schema（`properties` + `required`）或示例对象。逐字复制每个字段到 `result.json`；`case_id` 取自输入。契约字段缺失时写 `null` 并在 `contract_field_status` 记录，不要用臆测值填满 schema。
5. 定位候选集合：常见键为 `candidates`、`papers`、`records`、`items`、`search_results`、`documents`，也可能嵌在 `input`/`data` 下。若结构未知，以 `task.md` 为准，并把实际路径写入 `evidence_log`。
6. 工作目录 `/app/work`；最终产物 `/app/output/result.json`。中间文件可放 `/app/work`，但提交包内不得含预制答案或正式测试输出。

## 3. 工作流

### 3.1 输入盘点与范围锁定

- 把研究问题与检索范围拆成可判定检查项：研究对象、人群/样本、干预或方法、结局/指标、时间、文献类型。
- 对每条候选保留原始 `id`、题名、作者、年份、载体、DOI/URL、摘要或文本片段、来源定位。缺失写 `null` 并标注“未提供”，不得猜测。
- 输出 `input_summary`：`input_total`、字段缺失计数、来源计数。候选为空则 `status=completed_empty`，说明“输入为空，未执行筛选”，不补造文献。

### 3.2 身份核对与工作单元去重

读取 `references/dedup-and-conflict.md`：

- 用规范化 DOI、arXiv/数据库基础 ID、规范化题名 + 第一作者 + 年份建立工作单元。
- 同一 ID 多版本合并，记录 `version_count` 与时间轴；预印本↔正式版配对，`preferred_citation` 指向正式版，预印本保留为变体并标注“未经同行评审”。
- **召回护栏**：合并只减少排名中的重复展示，不丢失任何原始 id——所有 `member_ids` 必须保留在记录中，且能被校验器覆盖到。
- 同一研究的不同结果论文不得仅因题名相近合并；低置信度配对进 `needs_review`，禁止静默合并。
- 题目明确标注的合成重复/冲突夹具（如 `search09`）按“输入夹具”处理：`fixture=true`，记录冲突来源，不当作预期答案，也不因是夹具而忽略。
- `dedup_summary`：`input_total`、`work_units`、`merged_count`、`needs_review_count`、`removed_duplicate_count`、`fixture_count`。

### 3.3 逐条相关性判定与分层

读取 `references/screening-rubric.md`：

- 对**每条**工作单元输出六维判定（案例自带维度时改用案例维度）：`research_question_fit`、`population_fit`、`method_fit`、`evidence_fit`、`time_fit`、`conflict_flag`。每维写取值 + 一句依据，依据必须引用输入字段或摘要片段。
- **先做词面诱饵检测（本题核心失效模式）**：若题名命中查询关键词，但摘要中的研究对象/人群/设计/结局均不匹配，判 `research_question_fit<=1` 并命中 E5；在 `rationale` 写出“题名命中词：X；摘要证据：Y；结论：词面命中、实质不匹配”。
- 三层决策 `include` / `pending` / `exclude`；证据角色 `core_evidence` / `method_reference` / `background`；案例自有 `relevance_level` 时同时输出原值。
- **优先区**：任务给出 k 则前 k 为优先复核区；未给出则前 20%（至少 1 条）。每条 `include` 标 `priority_zone=review_first`，其余 `later`；需要人工裁决的进 `review_queue` 并给 `review_reason`。保证 `core_evidence` 不会排在 `pending`/`exclude` 之后。
- 硬排除：对象/人群错配、设计不适用、时间越界、仅题名命中、结局错配。命中即 `exclude` 并写明编号。案例标准不同时以案例为准。
- 证据层级：`metadata_only` / `abstract` / `section`。未读到指定章节不得写 `section`，不得补写样本量或统计数字。
- 每条理由写清命中条件、依据文本、置信度 `high/medium/low`；禁止只写“相关”“不重要”。

### 3.4 可解释排序

读取 `references/ranking-and-trace.md`：

- 默认分数 `score = 2*research_question_fit + 1*population_fit + 2*method_fit + 1*evidence_fit + 1*time_fit - 2*conflict_flag`；若案例给出评分口径，改用案例口径并在 `ranking_rules` 注明来源。
- 排序键：决策层 `include > pending > exclude` → `score` 降序 → `evidence_fit` 降序 → 年份降序 → 规范化题名升序 → 原始顺序升序。任何同分给出 `tie_break_reason`，规则原文写入 `ranking_rules`。
- `ranking` 每项含 `rank`、`work_unit_id`、`decision`、`score`、`tie_break_reason`、`priority_zone`。合并后的预印本/正式版只出现一条。
- **基线对照（可验证增益）**：对每条记录同时计算一个“朴素基线分”= 查询词在题名中的命中数（纯词面），写入 `baseline_title_hits`；在 `diagnostics` 中给出 `baseline_top5` 与 `skill_top5` 的 `work_unit_id` 列表及差异说明。这是诚实、可复现的对照代理，不冒充官方白板分数。

### 3.5 证据记录、状态与不确定性

- `evidence_log` 至少含：`read_input`、`case_standard`（或“未提供”）、`output_contract`、`candidate_path`、`rule_bundle`、`early_save`、`dedup`、`screen`、`rank`、`baseline_compare`、`validate`。每条含 `step`、`action`、`source_locator`、`timestamp`、`detail`。
- `status` 取 `completed` / `completed_empty` / `partial` / `failed`；材料缺失、权限不足、接口异常、标注冲突分别说明，不混为一谈，不补造文献或分数。
- `uncertainty` 每项含 `work_unit_id`、`reason`、`impact`、`suggested_action`；低置信度去重、摘要缺失、标注分歧必须进入。
- `change_record` 每项含 `step`、`from`、`to`、`reason`、`timestamp`；无变更写空数组并说明。
- `baseline failure mode → 本 Skill 对策` 写在 `SUBMISSION.md`，运行时不必重复输出。

### 3.6 产出 result.json

优先用脚本保证结构与覆盖：

```bash
python /skills/weekly-skill/scripts/build_result.py \
  --case /input/case.json --findings /app/work/findings.json \
  --out /app/output/result.json
python /skills/weekly-skill/scripts/validate_result.py \
  --case /input/case.json --result /app/output/result.json
```

`findings.json` 由 Agent 逐条判定后写入 `/app/work`，格式见 `assets/result_template.json`。脚本不可用时按同模板手写并自查。

交付前核对：所有原始候选 id 都出现；`case_id` 一致；契约字段齐全；每条决定有理由与来源；排名无重复工作单元；`status`/`uncertainty`/`change_record` 已明确；`diagnostics` 存在。

## 4. 异常处理

| 情形 | 处理方式 |
|---|---|
| 候选集为空 | `completed_empty`，不外检、不补造 |
| 摘要/年份缺失 | 写 `null` + “未提供”，`evidence_fit=0`，进 `pending` 与 `uncertainty` |
| 标注标准互相冲突 | 不自行裁定，`pending` + `conflict_flag=1` + `uncertainty` 写双方 |
| 案例标准与本 Skill 默认冲突 | 案例优先，`assumptions` 记录覆盖项 |
| 大量同分 | 严格用 3.4 平局规则，写入 `ranking_rules` |
| 接口/权限异常 | 记录 `failed`/`partial` 与具体环节，不猜测缺失数据 |
| 合成重复/冲突夹具 | `fixture=true`，合并并记录冲突，不视为预期答案 |
| 预算接近上限 | 保留已落盘的 `partial` 结果，优先全量覆盖与证据，再改进排序 |

## 5. 纪律与边界

- 不联网检索、不调用外部文献库、不下载 PDF；事实范围仅 `/input` 文件。
- 不凭记忆生成题录、DOI、作者、年份、引用数或影响因子。
- 不把模型推断写成作者结论；区分“作者报告”“本次归纳”“待验证推断”。
- 不提交预制答案或正式测试输出；提交包只含 Skill 本体与文本资源。
- 遵守 64 请求 / 900 秒 / 16384 tokens 预算；先保证全量覆盖与证据可复核。

## 6. 随包资源

- `references/screening-rubric.md`：分层标签、判定条件、词面诱饵检测、边界案例与硬排除。
- `references/dedup-and-conflict.md`：版本合并、预印本/正式版配对、召回护栏、夹具处理。
- `references/ranking-and-trace.md`：打分公式、平局规则、优先区/复核队列、基线对照、字段清单。
- `scripts/build_result.py`、`scripts/validate_result.py`：纯标准库构建与校验。
- `assets/result_template.json`：字段模板（示意，非任何案例答案）。
- `examples/synthetic/`：最小可运行示例（合成输入 + 实际脚本输出 + 校验报告，标注为示例）。
- `README.md`、`config.json`：调用说明与依赖清单。
