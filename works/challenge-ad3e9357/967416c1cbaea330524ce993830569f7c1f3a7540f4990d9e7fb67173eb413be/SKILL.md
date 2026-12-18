---
name: patent-literature-search-evidence-chain
description: 面向专利与技术文献检索的 Agent Skill。给定科研问题、号码或主题约束，产出可追溯候选集、检索式、字段规范化记录、同族/去重/版本合并依据、法律状态核验口径、授权边界分级、覆盖率可证分母和遗漏说明，并输出符合 output_contract 的 result.json。适用于需要保留筛选依据而非只给结论的查新、专利族定位与主题检索任务。
---

# 专利与技术文献检索：证据链 Skill

## 1. 用途与适用条件

本 Skill 用于把“检索到什么”变成“每条结论为何可信、如何复跑”。适用于：
- 从公开号、申请号、授权号、优先权号定位专利并规范化；
- 围绕技术主题用关键词 + IPC/CPC + 申请人 + 引证组合检索；
- 合并同族、去重、区分简单族与扩展族口径；
- 核验法律状态并标注来源、查询日期与滞后风险；
- 记录数据源许可与能力降级；
- 输出可复核候选集、排序/筛选依据、覆盖率与遗漏说明。

不适用：专利撰写、侵权判定、自由实施结论、专利价值评估、法律意见；不绕过付费墙或登录墙，不上传受限数据，不展示受限库原文。

## 2. 输入

实际运行时读取 `/input/case.json` 与 `task.md`（或环境给出的等价路径）。期望字段（缺失即记录为缺失，不推断）：
- `case_id`：案例标识，原样回填。
- `research_question` / `task`：研究问题或任务说明。
- `seed_numbers`：公开号/申请号/授权号/优先权号列表，可为空。
- `topic`：技术主题词，可为空。
- `classifications`：IPC/CPC 等分类号，可为空。
- `applicants`：申请人/机构，可为空。
- `date_range`：检索截止日期或时间窗；缺省时记录“未给定截止日期”。
- `sources_allowed`：允许使用的库/文件/公开来源清单及其许可说明。
- `deliverable_contract`：期望输出字段（若与下方 default 不同，以输入为准）。

原则：只使用输入中列出的来源与实际可读文件；不得据领域标签补造条目、号码或状态。

## 3. 主流程（必须按序执行并留痕）

### 步骤 0：界定范围与截止日期
写出：研究对象（号码型 / 主题型 / 混合）、检索面（目标专利、同族、同主题技术文献、法律状态、授权边界）、检索截止日期（`search_cutoff`）。截止日期决定候选集分母；未给定则用运行日期并在输出标注“截止日期由运行日推定”。

### 步骤 1：号码规范化
对每个号码记录原始串、规范化串、规则、判定：
- 去空格、连字符、斜杠；保留国家/组织代码前缀（如 US、WO、EP、CN）。
- 区分 `kind_code`（如 A1、B2）与流水号；kind code 不同不等于不同专利，但可能代表不同公布阶段。
- 公开号、申请号、授权号分别登记，禁止互换；无法判定的标记 `number_type=unknown` 并列入人工复核。
- 输出 `normalization_log`：`{raw, normalized, number_type, rule, confidence, note}`。

### 步骤 2：建检索式（号码型与主题型分开）
号码型：以规范化号码 + 同族键（优先权号/申请号）为入口，逐条回源取回著录项。
主题型：至少给出两个维度组合，写成可读布尔式，例如 `(关键词A OR 关键词B) AND (IPC/CPC 主组) AND 申请人范围`。技术文献与专利文献分别建式，说明二者检索逻辑差异（前者偏题名/摘要/引文与学术库，后者偏分类号/权利要求/族）。每条检索式登记 `query_id, expression, source, fields, executed_at, hits`。

### 步骤 3：取回候选并绑定来源
每条候选记录：`record_id, source_native_id, country_code, source_name, source_version, query_id, retrieved_at, raw_locator`；`record_id` 必须由 `source_name + source_native_id + country_code` 生成，不得用跨库归一化后的公开号单独充当记录标识；`source_native_id` 保留该来源内的原始条目编号。（页码/条目/文件偏移/URL 中不含凭证的部分）。字段抽取单独记录 `extraction_rule`，区分“源字段原值”与“规范化值”。不得把二手聚合站数据写成“官方著录项”。

### 步骤 4：去重、同族与版本合并
- 去重键优先级：规范化公开号（不含 kind code）+申请号+国别 → 申请号+优先权日 → 优先权号集合。kind code 不是去重键：A1/B2 等不同公布阶段必须保留为同一逻辑专利下的多个版本记录，不得因为 kind code 不同而删除。
- 同族判定：以优先权号集合交集为主证据，申请号一致为辅证；口径分 `simple`（同一直系优先权）与 `extended`（含间接优先权/继续案），逐组记录 `family_key, member_ids, basis, scope, confidence`。
- 版本合并：同一专利的不同公布阶段（A1/B2 等）合并为一个逻辑条目但保留全部版本号与各自 claims 出处；不得用后一版本 claims 代替前一版本。
- 任何合并必须能反查：列出被合并 id 与被保留 id。

### 步骤 5：法律状态核验
每条状态记录：`record_id, status, status_date, source, source_type(登记/转载/未知), queried_at, lag_risk, conflict_flag`。规则：
- 只有来源标为官方登记或输入明确授权的数据才可给“确认”强度；转载页面仅记“线索”并标 `needs_official_check=true`。
- 状态冲突时保留全部冲突值，`conflict_flag=true`，不择一裁决。
- 状态滞后风险必须写明（如“查询日之后可能变更”）。

### 步骤 6：授权边界分级
对每个来源记 `license_name, allowed_fields, display_scope, retention, tier(green/yellow/red)`，并给降级方案：red 源不出原文、只出“存在性+指针”；yellow 源只出元数据摘要；green 源可出结构化元数据。受限库不抓取、不展示原文。

### 步骤 7：排序与筛选依据
定义排序键并公开：先在候选集内剔除所有 license tier 为 red 的记录，只对剩余记录按“证据强度（官方登记>授权元数据>聚合线索）→ 相关性（主题命中维度数）→ 时间窗口 → record_id 稳定排序”生成序列；被剔除的 red 记录单独进入 boundaries 或 withheld 清单，并说明剔除原因是不可展示权限而非相关性不足。每条结果给 `relevance_basis`（命中哪些词/分类/引证）与 `exclusion_reason`（若被筛掉）。保留至少 1 条反例或边界条目并说明为何未入选，防止只报支持性证据。

### 步骤 8：覆盖率（分母必须可证）
分母来源只能是：输入给定号码数、指定来源在截止日期内的可枚举命中数、或明确写出的检索式返回集。每个分母登记 `denominator_id, definition, count, evidence_locator`。计算 `coverage = 已处理且留证条目 / 可证分母`，分母不可证时标 `coverage=null` 并说明原因，禁止用“估计全库”当分母。

### 步骤 9：异常与遗漏
逐类填写：无命中、鉴权失败、限流、字段缺失、权限不足、状态冲突、同族口径不明。每项给“已完成/未完成”与建议人工复核动作。空结果不补造，只写“在该来源该检索式下未命中”。

## 4. 输出

写入 `/app/output/result.json`，顶层含 `case_id` 与 `output_contract` 要求的所有字段；default 结构：
```json
{
  "case_id": "<原样>",
  "status": "complete|partial|failed",
  "search_scope": {"research_question":"","search_cutoff":"","search_faces":[],"cutoff_basis":""},
  "number_normalization": [],
  "queries": [],
  "candidates": [],
  "families": [],
  "legal_status": [],
  "license_tiers": [],
  "ranking": {"keys":[],"ordered_ids":[]},
  "coverage": {"denominators":[],"value":null,"note":""},
  "exceptions": [],
  "counterexamples": [],
  "uncertainty": [],
  "change_log": []
}
```
必填最小集：`case_id,status,search_scope,candidates,queries,coverage,exceptions,uncertainty`。缺字段写 null 并在 `uncertainty` 说明，不留空想值。

同时按需产出供人复核的 `evidence.md`（来源、查询日、规范化记录、族表、覆盖率分母）与早存的部分结果；Office/图类产物另存 PDF/PNG 预览。

## 5. 具体示例（示意，非正式案例结果）

输入片段（示例）：`seed_numbers=["US 2021/0123456 A1"]`，`search_cutoff="2024-06-30"`。
处理：规范化为 `US20210123456A1`，`number_type=publication`；以优先权号找同族，simple 口径记 2 成员、extended 记 3 成员并写明 basis；状态源若为聚合页面，标 `needs_official_check=true`、`conflict_flag=false`、`lag_risk="查询后可能变更"`。
输出示意：`coverage.denominators=[{denominator_id:"D1",definition:"输入 seed 数",count:1,evidence_locator:"case.json.seed_numbers"}]`，`value=1.0`。此段明确为接口示意。

## 6. 失败处理与验收

失败处理：输入缺失→记缺失并降级；来源不可读→记 `auth_failed`/`rate_limited` 并保留已完成部分；无命中→记空结果不补造；号码无法判定→`unknown` 入人工复核；族或状态冲突→并列保留。运行中随时先落盘部分 `result.json` 再增量完善。
验收自查：
1. `case_id` 与输入一致；JSON 可解析且闭合。
2. 每条候选有来源、版本、检索式、取回时间、定位符。
3. 每个号码有规范化记录；公开/申请/授权号未混用。
4. 每个族/合并有 basis 与口径；能反查被合并 id。
5. 每条状态有来源类型与查询日；转载不作登记依据。
6. 每个分母有 count 与 evidence_locator；否则 coverage 为 null。
7. 至少一条反例/边界条目。
8. 异常逐类给出已完成/未完成。
9. 不含凭证、不展示受限原文、不写未运行的分数。

## 7. 依赖与限制

仅依赖标准文本处理与输入中提供的真实文件；不假设联网可达，不抓取受限库。字段口径与族判定规则按本文件，版本以运行日志为准，后续修改记入 `change_log`。

## 运行时通用核查步骤

在执行号码型或混合型检索时，应在步骤 1 与步骤 2 之间增加“号码类型锁定核查”：对每个规范化号码先核对其公开号、申请号、授权号或优先权号类型，不得仅凭该号码出现在检索框中就进入候选绑定；若输入中的多个号码共享部分数字但类型标记不同，须分别登记为独立条目，并用 `normalization_log` 中的 `number_type` 与候选记录中的 `source_native_id` 做交叉核对，防止把申请号当作公开号取回著录项。

在步骤 4 执行去重与同族合并前，增加“候选绑定核验”：逐条检查 `record_id` 是否由 `source_name + source_native_id + country_code` 生成，且 `raw_locator` 是否保留到页码、条目或文件偏移等可复核位置。若同一逻辑专利存在 A1、B2 等不同公布阶段，必须先按“规范化公开号（不含 kind code）+ 申请号 + 优先权集合”生成版本键，再比较同一版本键内的权项差异；不得在版本合并前直接比较权项文本，也不得用后一公布阶段权项代替前一阶段权项。

在步骤 7 排序前，增加“授权边界先验核查”：对每条候选记录先判断其来源或文件是否为受限、登录墙或仅允许元数据展示。若来源不在输入 `sources_allowed` 内，或来源许可层级为 red/yellow，则不得进入最终展示排序；red 记录只保留存在性与指针，yellow 记录只保留元数据摘要，green 记录才可输出结构化元数据。涉及技术文献与专利文献对照时，要用各自的原始来源定位区分“专利著录项”与“技术文献元数据”，不得把同类记录跨库合并后统称为官方著录项。

最后，在步骤 9 的异常表中增加“疑似类型混淆”和“疑似版本越界”两类：前者用于登记号码类型无法判定、同一数字串在不同来源被当成不同号码类型、或候选绑定与输入号码类型不一致；后者用于登记版本比较发生在合并前、权项版本未绑定到具体来源、或技术文献与专利文献被混在同一个去重键下。每类须写清已完成与未完成动作，并给出下一步人工复核入口，避免仅用“字段缺失”笼统概括。
