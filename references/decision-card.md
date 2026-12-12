# 判定卡（v5 · 精简合并版）

本卡合并了旧的 `screening-rubric.md`、`dedup-and-conflict.md`、`ranking-and-trace.md`，是 `SKILL.md` 各规则的展开与边界案例补充。**主流程不强制加载本卡**；遇到边界案例、低置信度配对或需要精确字段清单时再读。

## 1. 词面诱饵：唯一重点失效模式

题目点名的失败是：题名出现查询关键词就被排到前面，但研究对象、人群、研究设计、结局都不匹配。处理顺序：

1. 先判断**题名是否命中查询关键词**，记为 `title_hit`。
2. `title_hit=true` 时，逐项核对摘要里是否真的出现：研究对象、人群/样本、方法/设计、结局/指标。
3. 四项都不匹配 → `research_question_fit<=1`、`exclude`、命中硬排除 E5，理由写成三段式：题名命中词 / 摘要证据 / 结论。
4. 反向必须检查：题名没命中关键词，但摘要对象、方法、结局实质匹配 → 不得因 `title_hit=false` 压低，应正常进入 `include` 候选。
5. 综述与原始研究混排：按证据角色区分。综述可以是 `method_reference` 或 `background`，但不能占据 `core_evidence` 的优先复核位，除非任务明确要综述。

## 2. 判定维度（案例无标准时的兜底）

逐条给 0–2 分，每分附一句来自输入字段或摘要的依据：

| 维度 | 0 分 | 2 分 |
|---|---|---|
| `research_question_fit` | 与问题无关或仅词面命中 | 直接回答问题 |
| `population_fit` | 人群/对象错配 | 一致 |
| `method_fit` | 设计/方法不适用 | 适用且适当 |
| `evidence_fit` | 元数据或摘要不足 | 摘要含可核对的证据信息 |
| `time_fit` | 超出时间窗 | 在时间窗内 |

案例给了自有维度、标签或阈值，一律覆盖上表，原值写入 `relevance_level`，并在 `assumptions` 记录覆盖来源。

## 3. 标签与证据角色

- 决策：`include` / `pending` / `exclude`。
- 证据角色：`core_evidence` / `method_reference` / `background`。
- 证据层级：`metadata_only` / `abstract` / `section`。没读到指定章节不得写 `section`，不补写样本量或统计值。
- 置信度：`high` / `medium` / `low`。低置信度必须进 `uncertainty`。
- 理由禁止只写「相关」「不重要」，必须写命中条件 + 依据文本 + 置信度。

## 4. 硬排除（编号便于复核）

- E1 研究对象错配
- E2 人群/样本错配
- E3 研究设计不适用
- E4 时间范围越界
- E5 仅题名命中、摘要实质不匹配
- E6 结局/指标错配

命中任一 → `exclude` 并在 `rationale` 写编号。案例标准不同时，以案例为准。

## 5. 去重与版本合并

工作单元键优先级：

1. 规范化 DOI（小写、去前缀、去空白）
2. arXiv / 数据库基础 ID（去掉版本号 v1/v2）
3. 规范化题名 + 第一作者姓氏 + 年份

- 同一 ID 多版本 → 合并为一个工作单元，记 `version_count` 与时间轴。
- 预印本 ↔ 正式版 → 配对，`preferred_citation` 指向正式版，预印本保留为变体并标注「未经同行评审」。
- **召回护栏**：合并只减少排名里的重复展示，绝不丢原始 id——所有 `member_ids` 保留，且能被逐 id 覆盖校验。
- 同一研究的不同结果论文不得仅因题名相近合并；低置信度配对进 `needs_review`，禁止静默合并。
- 题目明确标注的合成重复导出/冲突意见（如 `search09`）标 `fixture=true`：记录冲突来源，不当作预期答案，也不因是夹具而忽略。
- `dedup_summary` 计数必须来自实际处理：`input_total`、`work_units`、`merged_count`、`needs_review_count`、`removed_duplicate_count`、`fixture_count`。

## 6. 排序与平局

默认分：`score = 2*RQ + 1*pop + 2*method + 1*evidence + 1*time - 2*conflict`。案例给了口径就用案例的，在 `ranking_rules` 注明来源。

排序键（逐级）：

1. 决策层 `include > pending > exclude`
2. `score` 降序
3. `evidence_fit` 降序
4. 年份降序
5. 规范化题名升序
6. 原始顺序升序

任何同分必须写 `tie_break_reason`，说明在第几级键上分开。`core_evidence` 不得排在 `pending`/`exclude` 之后。任务给 k 则前 k 为 `priority_zone=review_first`；未给则前 20%（至少 1 条）。需要人工裁决的进 `review_queue` 并写 `review_reason`。

## 7. 可复核字段清单

`ranking` 每项含：`rank`、`work_unit_id`、`decision`、`score`、`tie_break_reason`、`priority_zone`。每条 `records` 含：原始 id、题名、决策、`relevance_level`（若案例自有）、证据角色、六维取值与依据、`rationale`、`evidence_quote`、`source_locator`、`confidence`、`evidence_level`、`member_ids`（若合并）。

`evidence_log` 至少 9 项：读输入、案例标准、契约、候选路径、早落盘、去重、判定、排序、校验。每项含 `step`、`action`、`source_locator`、`timestamp`、`detail`。

`status` 取 `completed` / `completed_empty` / `partial` / `failed`。材料缺失、权限不足、接口异常、标注冲突分别说明，不混为一谈，不补造文献或分数。

`uncertainty` 每项含 `work_unit_id`、`reason`、`impact`、`suggested_action`。`change_record` 每项含 `step`、`from`、`to`、`reason`、`timestamp`。
