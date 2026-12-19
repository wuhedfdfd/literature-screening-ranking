---
name: patent-literature-search-evidence-chain
description: 面向专利与技术文献检索的 Agent Skill。给定科研问题、号码或主题约束，产出可追溯候选集、检索式、字段规范化记录、同族/去重/版本合并依据、法律状态核验口径、授权边界分级、覆盖率可证分母和遗漏说明，并输出符合 output_contract 的 result.json。适用于需要保留筛选依据而非只给结论的查新、专利族定位与主题检索任务。
---

# 专利与技术文献检索：证据链 Skill

## 1. 用途与适用条件

本 Skill 用于把检索结论转变为可复核证据链，适用于：
- 从公开号、申请号、授权号、优先权号定位专利并规范化；
- 围绕技术主题用关键词、IPC/CPC、申请人和引证组合检索；
- 合并同族、去重、区分公布阶段版本；
- 核验法律状态并标注来源、查询日期与滞后风险；
- 记录数据源许可、展示边界与降级方案；
- 输出候选集、排序/筛选依据、覆盖率与遗漏说明。

不适用于专利撰写、侵权判定、自由实施结论、专利价值评估或法律意见；不绕过付费墙、登录墙或上传受限数据。

## 2. 运行时启动（必须先执行）

1. 先读 `/input/case.json` 与 `/input/task.md`；若缺失，从环境变量或工作目录定位并记录实际路径。
2. 读 `environment/resources.yaml`，只使用其中列出的可用来源、文件和工具。
3. 从输入中解析 `case_id` 与 `output_contract`。若 `output_contract` 缺失，使用默认骨架：`case_id,status,search_scope,candidates,queries,coverage,exceptions,uncertainty`，并补加可追溯字段。
4. 在 `/app/work/<case_id>/` 下初始化运行目录，建立 `run_log.md`，记录启动时间、输入文件路径、可用来源数量和 contract 字段。
5. 立即写 `/app/output/result.json` 骨架：`case_id` 回填，`status=partial`，所有 `output_contract` 字段初值为 null 或空表，`change_log` 首条写启动事件。
6. 之后每完成一个步骤就重写一次 result.json 并同步追加 run_log，不等到最后一次性写盘。
7. 不把正式案例答案、白板、隐藏评语或账号凭证写入交付包。

## 3. 输入约定

输入字段有则处理，无则记录缺失，不推断：
- `case_id`：案例标识，原样回填。
- `research_question` / `task`：研究问题或任务说明。
- `seed_numbers`：公开号/申请号/授权号/优先权号列表，可为空。
- `topic`：技术主题词，可为空。
- `classifications`：IPC/CPC 等分类号，可为空。
- `applicants`：申请人/机构，可为空。
- `date_range`：检索截止日期或时间窗；缺省时记录“未给定截止日期”。
- `sources_allowed`：允许使用的库/文件/公开来源清单及其许可说明。
- `deliverable_contract` / `output_contract`：期望输出字段；若与默认不同，以输入为准。

原则：只使用输入中列出的来源与实际可读文件；不得据领域标签补造条目、号码或状态。

## 4. 主流程

### 步骤 0：界定检索范围与截止日期
写出研究对象，即号码型、主题型或混合型；检索面包括目标专利、同族、同主题技术文献、法律状态和授权边界；写清 `search_cutoff` 及其依据。截止日期决定候选集分母；未给定则用运行日期并在输出标注“截止日期由运行日推定”。

### 步骤 1：号码规范化
对每个号码记录原始串、规范化串、规则、判定：
- 去空格、连字符、斜杠；保留国家/组织代码前缀，如 US、WO、EP、CN。
- 区分 `kind_code`，如 A1、B2，与流水号；kind code 不同不等于不同专利，但可能代表不同公布阶段。
- 公开号、申请号、授权号分别登记，禁止互换；无法判定时标记 `number_type=unknown` 并列入人工复核。
- 输出 `normalization_log`，每项至少含 `raw, normalized, number_type, rule, confidence, note`。

### 步骤 2：检索式构造
号码型以规范化号码与同族键为入口，逐条回源取回著录项。主题型至少给出两个维度组合，写成可读布尔式，例如关键词组 AND IPC/CPC 主组 AND 申请人范围。专利文献与技术文献分别建式，并说明二者检索逻辑差异。每条检索式登记 `query_id, expression, source, fields, executed_at, hits`。

### 步骤 3：取回候选并绑定来源
每条候选记录需有 `record_id, source_native_id, country_code, source_name, source_version, query_id, retrieved_at, raw_locator`。`record_id` 必须由 `source_name + source_native_id + country_code` 生成，不得用跨库归一化后的公开号单独充当记录标识。`raw_locator` 保留到页码、条目、文件偏移或 URL 中可复核部分。字段抽取单独记录 `extraction_rule`，区分源字段原值与规范化值；不得把二手聚合站数据写成官方著录项。

### 步骤 4：去重、同族与版本合并
- 去重键优先级：规范化公开号（不含 kind code）+申请号+国别，再到申请号+优先权日，再到优先权号集合。kind code 不是去重键；A1、B2 等不同公布阶段必须保留为同一逻辑专利下的多个版本记录，不得因为 kind code 不同而删除。
- 同族判定以优先权号集合交集为主证据，申请号一致为辅证；口径分 `simple` 与 `extended`，逐组记录 `family_key, member_ids, basis, scope, confidence`。
- 版本合并时保留全部版本号与各自 claims 出处，不得用后一公布阶段权项代替前一阶段。
- 任何合并必须能反查：列出被合并 id 与被保留 id。

### 步骤 5：法律状态核验
每条状态记录需有 `record_id, status, status_date, source, source_type, queried_at, lag_risk, conflict_flag`。只有来源标为官方登记或输入明确授权的数据才可给确认强度；转载页面仅记线索并标 `needs_official_check=true`。状态冲突时保留全部冲突值，`conflict_flag=true`，不择一裁决。状态滞后风险必须写明，例如“查询日之后可能变更”。

### 步骤 6：授权边界分级
对每个来源记 `license_name, allowed_fields, display_scope, retention, tier`，tier 分 green/yellow/red。red 源不出原文，只出存在性与指针；yellow 源只出元数据摘要；green 源可出结构化元数据。受限库不抓取、不展示原文。

### 步骤 7：排序与筛选依据
先在候选集内剔除所有 license tier 为 red 的记录，只对剩余记录按“证据强度，即官方登记强于授权元数据强于聚合线索；相关性，即主题命中维度数；时间窗口；record_id 稳定排序”生成序列。被剔除的 red 记录单独进入 boundaries 或 withheld 清单，并说明剔除原因是不可展示权限而非相关性不足。每条结果给 `relevance_basis` 与 `exclusion_reason`（若被筛掉）。保留至少 1 条反例或边界条目并说明为何未入选。

### 步骤 8：覆盖率为可证分母
覆盖率分母来源只能是：输入给定号码数、指定来源在截止日期内的可枚举命中数、或明确写出的检索式返回集。每个分母登记 `denominator_id, definition, count, evidence_locator`。计算 `coverage = 已处理且留证条目 / 可证分母`；分母不可证时标 `coverage=null` 并说明原因，禁止用“估计全库”当分母。

### 步骤 9：异常与遗漏
逐类填写无命中、鉴权失败、限流、字段缺失、权限不足、状态冲突、同族口径不明。每项给已完成/未完成与建议人工复核动作。空结果不补造，只写“在该来源该检索式下未命中”。

### 步骤 10：最终交付与校验
把最终结果写入 `/app/output/result.json`，顶层包含 `case_id` 与原始 `output_contract` 要求的所有字段，另加 `status`、`change_log`、`uncertainty` 和可追溯证据字段。默认结构至少包含 `search_scope, number_normalization, queries, candidates, families, legal_status, license_tiers, ranking, coverage, exceptions, counterexamples, uncertainty, change_log`。缺字段写 null 并在 `uncertainty` 说明。同时产出供人复核的 `evidence.md`，记录来源、查询日、规范化记录、族表、覆盖率分母。Office、图类产物另存 PDF/PNG 预览。

## 5. 最小调用示例（示意，非正式案例结果）

输入 `/input/case.json` 的 `case_id` 为 `demo`，包含一个公开号示例 `US 2021/0123456 A1`，未给截止日期；`output_contract` 要求返回 `case_id,status,candidates,queries,coverage,exceptions`。执行时先读入文件和 resources 清单，创建骨架 result.json，再把该号码规范化为 `US20210123456A1` 且 `number_type=publication`，建立号码检索式，取回候选并绑定来源。若状态仅来自聚合页，则标 `needs_official_check=true`；若授权 tier 为 red，则不进入最终排序。最后写回 result.json 并生成 evidence.md。此段仅说明接口与流程，不冒充正式案例结果。

## 6. 失败处理与降级

- 输入缺失：记录缺失字段，继续执行可做部分，最终状态为 partial 或 failed。
- 来源不可读：记 `auth_failed` 或 `rate_limited`，保留已完成部分。
- 无命中：记空结果不补造，写清对应来源与检索式。
- 号码无法判定：`number_type=unknown` 入人工复核。
- 族或状态冲突：并列保留，不强行裁决。
- JSON 写盘失败：先在工作目录保留可解析的备份文件，再在交付说明中给出实际路径。
- 每个步骤先落盘部分结果再增量完善；不得因最后一步失败而丢失前序证据。

## 7. 验收自查

1. `case_id` 与输入一致；result.json 可解析且闭合。
2. `output_contract` 中的字段全部存在，缺失字段为 null 并说明。
3. 每条候选有来源、版本、检索式、取回时间、定位符。
4. 每个号码有规范化记录；公开/申请/授权号未混用。
5. 每个族或合并有 basis 与口径；能反查被合并 id。
6. 每条状态有来源类型与查询日；转载不作登记依据。
7. 每个分母有 count 与 evidence_locator；否则 coverage 为 null。
8. 至少一条反例或边界条目。
9. 异常逐类给出已完成/未完成。
10. 不含凭证、不展示受限原文、不写未运行的分数。

## 8. 依赖与限制

仅依赖标准文本处理与输入中提供的真实文件；不假设联网可达，不抓取受限库。字段口径与族判定规则按本文件，版本以运行日志为准，后续修改记入 `change_log`。本 Skill 不替代专利审查、法律意见或商业数据库授权判断。
