---
name: lit-quality-appraisal
description: 结构化文献检索与质量评价 Skill。围绕指定科研问题，在限定的公开检索库（Crossref、Europe PMC）与用户提供的本地材料范围内检索、去重、排序并进行“维度—判断—证据—等级”评价；覆盖研究设计、证据充分性、偏倚风险、报告完整性四类维度；每条判断绑定可定位原文证据，不可评估时显式弃权。当用户需要“找到文献并保留筛选依据、做质量评价、做偏倚风险评价”时调用。
---

# lit-quality-appraisal

## 1. 用途与适用条件

本 Skill 把“文献检索 + 质量评价”做成可复核的闭环，而不是生成一段泛化摘要。适用于：给定一个科研问题或一组候选文献，需要在限定检索源与截止日期内，产出可追溯的候选集、筛选/排序依据、逐条质量评价表和遗漏说明。

适用文献类型：观察性研究（队列/病例对照/横断面）、随机对照试验、诊断准确性研究、系统综述/Meta 分析。本 Skill 不替代同行评审、事实核验、临床或政策决策，也不主张任何“全网最新/全球新颖性”结论。

不适用：需要全文但全文不可得且作者无法提供补充材料、需要专业统计复算、需要生物/临床操作。遇到这类情况按第 6 节输出部分结果与限制。

## 2. 输入

- `case_id`：案例标识（必填，来自 `/input/case.json`）。
- `research_question`：科研问题（必填）。缺失时先在输出中标注 `status=blocked_missing_question`，不得自行编造。
- `inclusion_criteria` / `exclusion_criteria`：纳入与排除标准（可缺，缺则按第 4.2 默认规则并声明）。
- `libraries`：检索源列表（必填，限定为 `crossref`、`europepmc`、`local_materials` 的子集）。不接受未列出的库。
- `date_cutoff`：检索截止日期，格式 `YYYY-MM-DD`（必填）。晚于此日期的记录不计入主结果，只进入“截止后增量”日志。
- `local_materials`：用户提供的本地文献文件路径（可选；PDF/DOCX 需按第 6.3 处理）。
- `max_candidates`：候选集上限（可选，默认 50）。

## 3. 输出

输出一份 JSON，字段固定；同时写 `/app/output/result.json`，包含 `case_id` 与全部原始契约字段。字段：

- `case_id`
- `research_question`
- `libraries_used`：实际使用的库列表。
- `date_cutoff`
- `queries`：每条 `{library, query_string, executed_at, hit_count_pre_dedup}`。
- `candidates`：主候选集（列表）。每条含：
  - `record_id`：去重后的稳定 ID（DOI 优先，否则 `hash(normalized_title|year|venue)[:12]`）。
  - `title`, `year`, `venue`, `authors_first3`, `doi`, `url`, `source_library`。
  - `relevance_basis`：与 `research_question` 的相关性依据（关键词命中、主题词命中、被纳入标准满足的条目，逐条列出命中词与字段）。
  - `dedup_log`：若由多条记录合并，记录被合并的原始 ID 列表与合并理由。
- `appraisal`：`candidates` 中每个 `record_id` 对应一张评价表，字段见第 4.4。
- `ranking`：排序后的 `record_id` 列表及排序键值。
- `coverage`：`{denominator_definition, denominator_value, denominator_evidence, retrieved, appraised, explicitly_skipped}`。分母必须可证：分母 = 各库检索式去重后可枚举的候选数（记录去重前后计数与去重规则），或本地材料清单条数；**不得使用隐藏的全库数量估计**。
- `omissions`：`[{reason, scope, evidence}]`，例如全文不可得、语言过滤、日期截止、接口报错。
- `status`：`ok` / `partial` / `blocked_*`，并附 `status_detail`。
- `uncertainty`：`[{record_id, field, note}]`。
- `change_log`：本次运行中的重试、合并、弃权与截止后增量记录。

## 4. 主流程

### 4.1 明确研究问题与检索范围

把 `research_question` 拆成 PICO/PEOS 要素（人群、暴露或干预、结局、研究设计、时间范围）。在输出 `research_question` 字段旁附 `question_elements`。若要素缺失，只能保留已知要素并在 `uncertainty` 中声明，不得补造。

### 4.2 构造检索式

每个库的输出必须包含：库名、查询串、执行时间、去重前命中数。规则：

- 关键词分组：人群、暴露/干预、结局、设计各用 OR 组，组间 AND。
- 每个词同步给出同义词/缩写；不依赖拼写容错。
- 若 `inclusion_criteria` 给出额外条件（年份、语言、文献类型），在查询串或后置过滤中体现，并在 `omissions` 声明被过滤的量。
- 默认排除标准：非同行评议预印本（如用户未提供且来源库标记为预印本）、非目标文献类型、同一 DOI 的版本记录（合并而非删除，见 4.3）。

### 4.3 去重与合并（重复记录、版本合并）

按顺序执行：

1. DOI 完全相同：合并为一条，保留元数据更完整者，`dedup_log` 记录全部来源 ID。
2. DOI 缺失：对标题归一化（小写、去标点、压缩空白）+ 年份 + 刊名归一化；三者全同判为同一条。
3. 标题高度相似但年份或刊名不同：判为“版本/前后版本”，合并为一条主记录，`dedup_log` 保留版本列表并标注 `version_mismatch=true`，进入 `uncertainty`。
4. 预印本与正式版并存：以正式版为主记录，预印本作为版本节点。

去重不允许静默丢弃：每条被合并记录都必须出现在某条主记录的 `dedup_log` 中。

### 4.4 逐条质量评价表（核心）

对每个入选 `record_id`，产出四类维度，每维给出若干条目。每条目结构固定：

```
{
  "dimension": "study_design|evidence_sufficiency|risk_of_bias|reporting_completeness",
  "item": "条目名（如 randomization_sequence_generation）",
  "judgement": "supported|not_supported|partial|not_applicable|evidence_insufficient",
  "evidence": [{"quote": "原文短句", "location": "page|section|table/figure id"}],
  "rationale": "由证据到判断的一句话推理"
}
```

强约束：

- `judgement=supported` 或 `not_supported` 时 `evidence` 至少一条且 `quote` 必须能在所标位置找到。若无法定位，必须改为 `evidence_insufficient`。
- `not_applicable` 仅当文献类型不适用该条目（如非 RCT 用随机化条目），需在 `rationale` 说明适用性判断。
- 禁止用摘要泛化句替代条目级判断。

各文献类型必测条目（最低集）：

- RCT：随机化序列生成、分配隐藏、盲法（受试者/实施者、结局评估者）、结局数据完整性、选择性报告、样本量依据。
- 队列/病例对照：暴露测量、结局确认、混杂控制（列出的混杂因素与调整方法）、失访处理、选择偏倚、选择性报告。
- 横断面：抽样方法、样本代表性、测量工具信效度、无应答偏倚。
- 诊断准确性：待评试验与参照标准、盲法、连续入组与病例谱、不确定结果处理。
- 系统综述/Meta：检索策略完整性、筛选与提取双人核查、偏倚风险评估工具、异质性处理、发表偏倚检验、GRADE 或等效分级。

四类维度各自的最低覆盖条目见附录 A，附录 A 与本文件同目录。

### 4.5 偏倚风险分级

按文献类型选择适用领域；每领域输出：`domain`、`judgement`（明确存在 `high` / 可能存在 `some_concerns` / 未见迹象 `low` / 证据不足 `evidence_insufficient`）、`evidence`、`rationale`。

汇总规则（必须在输出中标出）：风险等级由领域结果汇总，若任一领域为 `high` 则总体为 high；否则若≥2 领域为 `some_concerns` 则总体为 some_concerns；否则若所有领域为 `low` 则总体为 low；其余情况为 `evidence_insufficient`。禁止只输出孤立等级标签。

### 4.6 排序

排序键顺序固定为：

1. `relevance_score`（`relevance_basis` 命中条目数归一化）。
2. `design_fit`（研究设计是否匹配问题）。
3. `evidence_sufficiency`（评价表 supported/partial 占比）。
4. `risk_of_bias`（low > some_concerns > evidence_insufficient > high）。

同分时按 `year` 降序、`record_id` 升序保证稳定。输出须同时给出每条排序键值，不能只给最终顺序。

### 4.7 遗漏与反例

`omissions` 必须包含：日期截止、全文不可得、接口异常、语言过滤、本地材料未提供；每条给 `scope`（影响哪些候选）与 `evidence`。必须主动记录至少一条反例（与主题相关但未纳入的候选及其排除理由），没有则说明“未发现反例”并给出检索依据。

## 5. 最小调用示例

输入（示例，非正式案例）：

```json
{"case_id":"demo-1","research_question":"某干预对某结局的影响","libraries":["crossref","europepmc"],"date_cutoff":"2024-12-31","max_candidates":10}
```

调用：把输入放入 `/input/case.json`，读取真题面 `/input/task.md`，执行第 4 节流程，写 `/app/output/result.json`。

示意输出（示例，标明为示例）：

```json
{"case_id":"demo-1","status":"ok","coverage":{"denominator_definition":"各库检索式去重后可枚举候选数","denominator_value":12,"denominator_evidence":"crossref hit 20 → 去重 9；europepmc hit 15 → 去重 3；合并 0","retrieved":10,"appraised":10,"explicitly_skipped":0},"omissions":[]}
```

## 6. 失败处理

### 6.1 无结果

检索式零命中：不补造文献，输出 `status=partial`，`omissions` 记录查询串与库名，建议放宽同义词或延后截止日期。

### 6.2 冲突元数据

同一记录在不同库年份/刊名/作者不一致：保留两条为同一主记录的版本节点，`uncertainty` 记入字段与来源，不合并关键判断依赖字段（如年份影响纳入时）。

### 6.3 权限与不可解析材料

- 全文不可得仅有摘要：评价条目只能基于摘要可得内容；无法判断的条目一律 `evidence_insufficient`，`status` 标 `partial`。
- PDF 无法解析：记录失败文件、尝试的解码方式、失败原因；不猜测内容；将该记录转入 `omissions`。
- 接口异常/限速：记录库名、时间、错误摘要、重试次数；失败库在 `libraries_used` 中保留但标注 `failed=true`，覆盖率分母按实际返回可枚举数计算并在 `coverage.denominator_evidence` 说明。

### 6.4 语言与预印本

语言过滤与预印本处理必须在 `omissions` 与 `change_log` 中显式声明，不得静默过滤。

## 7. 复核入口

- 输入输出均为 JSON，第二人可对 `appraisal[*].evidence[*].location` 逐条回到原文；若原文位置不存在或引用不符，判该条不可复核。
- 分歧记录：`disagreements` 字段列出双方判断不一致的条目、双方依据与裁决记录。
- 裁决规则：以证据可定位者为优先；双方均不可定位则改判 `evidence_insufficient`。
- 复核结论写入 `change_log`，可沉淀为条目判据改进。

## 8. 依赖与限制

- 依赖：Crossref REST API、Europe PMC REST API、本地文件系统读取。版本以运行时返回为准；运行工具与路径见 `environment/resources.yaml`。
- 不使用任何未声明的个人路径、凭证或外部服务。
- 所有检索受 `date_cutoff` 限制；任何“最新/全球覆盖”表述均不可主张。
- 本 Skill 不执行生物实验、不提供临床决策建议。

## 证据位置核验与维度风险一致性

本 Skill 在现有“维度—判断—证据—等级”评价流程中，增加一个通用的证据位置核验步骤。该步骤不改变既有评价维度或偏倚分级阈值，而是在每条评价记录生成后、写入最终结果前执行，用于检查判断等级与证据位置之间是否一致。

核验步骤包括：

1. 对每条 `judgement` 为 `supported` 或 `not_supported` 的记录，确认 `evidence` 至少包含一条 `quote`，并将 `quote` 与 `location` 绑定。若 `location` 只有章节级信息，而没有页码、段落、图号或表号等更精确的定位，则将该条标记为待复核，而不是直接视为可定位。
2. 对同一文献内多个条目使用相同 `quote` 或相同 `location` 的情况，要求补充区分依据。例如，若“随机化序列生成”和“分配隐藏”都引用同一句方法描述，需要说明该句同时支持两个条目的理由，否则将其中较弱的一项降为 `partial` 或 `evidence_insufficient`。
3. 当维度风险判断为 `high` 或 `some_concerns` 时，检查其依据是否来自同一个高风险条目，而不是仅来自作者未报告某项信息的缺失。若原文只是未报告，不应直接判定为高风险，而应优先判为 `evidence_insufficient`，除非有明确证据显示相应操作不当。
4. 对 `not_applicable` 条目，确认适用性理由是否引用了文献类型的判断依据，例如研究是否为 RCT、是否使用了参照标准。若理由只重复条目名称，不视为完成适用性核验。
5. 对全文不可得或仅有摘要的情况，将无法定位的评价条目改为 `evidence_insufficient`，同时在 `uncertainty` 中记录章节、图表或页码不可得的原因，避免通过与摘要泛化句结合来弥补证据位置不足。

该核验不引入新的外部文献或统计方法，也不需要额外接口调用。执行结果写入相应条目的 `rationale` 或该记录的 `change_log`，便于第二人复核。核验后，仍保留原有四类维度、风险领域和分级阈值，只对证据位置不清或维度与证据不一致的记录进行降级或标注，使评价表更符合“每条关键判断必须回到原文位置”的要求。
