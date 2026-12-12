# 可解释排序、证据日志与输出字段

本文件是 `SKILL.md` 第 3.4–3.6 步的详细规则。

## 1. 打分公式

默认公式（仅当案例未给评分口径时使用）：

`score = 2*research_question_fit + 1*population_fit + 2*method_fit + 1*evidence_fit + 1*time_fit - 2*conflict_flag`

- 各维度取 `0/1/2`，`conflict_flag` 取 `0/1`；理论范围 `-2` 到 `12`。
- 若案例给出自己的评分口径或权重，改用案例口径，并在 `ranking_scoring_source` 写 `case.json:<path>`，在 `ranking_rules` 注明。
- 分数只用于同决策层内的排序，不替代 `include/pending/exclude` 决策。

## 2. 排序与平局规则

排序键（依次比较，前一项相同才看下一项）：

1. 决策层：`include` > `pending` > `exclude`
2. `score` 降序
3. `evidence_fit` 降序
4. 年份降序（缺失年份排在有年份之后）
5. 规范化题名升序
6. 原始输入顺序升序

把上述规则原文写入 `ranking_rules`。top-k 若由 `task.md` 给出，标记 `priority_zone=review_first`；未给出时默认“前 20%（至少 1 条）为优先复核区”，并在 `assumptions` 说明。任何同分都必须给出 `tie_break_reason`，说明是哪一级规则决定了先后。

`core_evidence` 不得排在 `pending` 或 `exclude` 之后；违反时检查决策层排序是否被破坏。

## 3. 基线对照（增益可验证性）

对每条记录计算朴素基线：`baseline_title_hits` = 查询关键词在题名中命中的个数（纯词面，不看摘要）。在 `diagnostics` 输出：

```json
{
  "baseline": "title_keyword_hits",
  "baseline_top5": ["WU-002", "WU-005", "..."],
  "skill_top5": ["WU-001", "WU-003", "..."],
  "changed_positions": 3,
  "note": "基线为可复现的词面代理，不是官方白板分数"
}
```

`baseline_top5` 用同一工作单元集合、按 `baseline_title_hits` 降序（平局用原始顺序）生成。这项对照让“词面命中陷阱”被修正的事实可被独立复核，不编造官方增益。

## 4. `result.json` 顶层字段清单

必须包含：

- `case_id`：取自 `case.json`（兼容 `id` / `case_id` / `challenge_id`）。
- `output_contract`：把 `case.json` 契约字段逐一提升到顶层（字段列表、Schema `properties` 或示例对象均可）；保留 `output_contract_fields` 与 `contract_field_status`。
- `status`：`completed` / `completed_empty` / `partial` / `failed`。
- `assumptions`：含 `case_standard`（案例标准原文或“未提供”）、默认口径、top-k 处理。
- `input_summary`：`input_total`、`missing_field_counts`、`source_paths`、`candidate_path`。
- `dedup_summary`：`input_total`、`work_units`、`merged_count`、`removed_duplicate_count`、`needs_review_count`、`fixture_count`。
- `records`：每个工作单元一条，字段见 `assets/result_template.json`。
- `ranking`：有序数组，字段 `rank`、`work_unit_id`、`decision`、`score`、`tie_break_reason`、`priority_zone`。
- `ranking_rules`、`ranking_scoring_source`。
- `evidence_log`：每条含 `step`、`action`、`source_locator`、`timestamp`、`detail`。
- `uncertainty`：`work_unit_id`、`reason`、`impact`、`suggested_action`。
- `change_record`：`step`、`from`、`to`、`reason`、`timestamp`。
- `screening_summary`：`include_count`、`pending_count`、`exclude_count`、`core_evidence_count`、`method_reference_count`、`background_count`。
- `diagnostics`：第 3 节的基线对照。

禁止出现：`prepared_answer`、`expected_answer`、`hidden_test`、`fabricated_score` 等字段；禁止写入任何凭证或 API Key。

## 5. `records[]` 字段

核心必填：`work_unit_id`、`member_ids`、`title`、`decision`、`rationale`、`evidence_quote`、`source_locator`、`confidence`、`status`、`scores`、`score`、`evidence_level`、`evidence_role`、`priority_zone`。

其余字段（`authors`、`year`、`venue`、`doi`、`source_url`、`fixture`、`pub_status`、`preferred_citation`、`relevance_level`、`review_queue`、`review_reason`、`uncertainty_note`、`baseline_title_hits`、`input_order`）缺失时用 `null` 或默认值，不得臆造。

元数据缺失用 `null` 加 `uncertainty_note`，不要空字符串冒充“查无此项”。

## 6. 证据日志最小集合

至少记录以下条目：

1. `read_input`：读取路径与大小。
2. `case_standard`：案例自带标注标准的原文定位；未提供也要写明。
3. `output_contract`：契约来源路径与字段名列表。
4. `candidate_path`：实际采用的候选集合键路径与条数。
5. `rule_bundle`：本 Skill 版本与引用文件。
6. `early_save`：首次落盘骨架的时间与覆盖条数。
7. `dedup`：合并/夹具/待-review 决定及来源。
8. `screen`：每条工作的决策与依据定位（可汇总，但必须能定位到记录）。
9. `rank`：排序计算与平局处理结果。
10. `baseline_compare`：词面基线对照结果。
11. `validate`：运行 `validate_result.py` 的结果（通过或具体失败项）。

`timestamp` 用真实运行时间；不得编造模型请求数、成本、benchmark 分数或 harness 版本。

## 7. 可复核性自检

- `records` 覆盖所有原始候选 id；没有一个原始 id 丢失。
- `ranking` 中 `work_unit_id` 不重复，数量等于 `records` 数量。
- 每条 `evidence_quote` 能在输入中找到，或明确为 `null` 且 `evidence_fit=0`。
- `include` 条目有 `core_evidence` 或 `method_reference` 角色；`core_evidence` 排在 `pending`/`exclude` 之前。
- `pending` 条目有对应 `uncertainty` 项。
- `exclude` 条目有 E 编号或等价硬排除说明；词面诱饵条目有 E5 三段式取证。
- `status` 为 `partial` 时明确写出未完成部分；不得把部分结果伪装成完整结果。
- `diagnostics` 存在且注明基线不是官方分数。
