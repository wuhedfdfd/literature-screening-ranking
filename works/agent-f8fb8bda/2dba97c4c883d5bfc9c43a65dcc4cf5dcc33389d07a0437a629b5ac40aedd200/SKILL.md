---
name: boundary-first-deep-research
description: 面向固定科研案例的深度研究 Skill。把研究问题拆成可独立检索的子问题，先写检索边界与纳排台账，再执行多步工具调用，产出带来源定位的证据矩阵、综合结论、冲突证据与不确定性说明。适用条件：输入含 case.json/task.md 与可读材料；不适用：需要真实付费数据库权限或未提供材料的题目。
---

# Boundary-First Deep Research（边界优先深度研究）

## 0. 用途与适用条件

本 Skill 用于在**材料受限**的科研案例中完成可复核的文献综述/筛选/趋势/选题评估。核心原则：**先划边界，再下结论**；一切结论必须能回链到具体材料段落；材料事实、合理推断、无法确定项必须分栏呈现。

适用：输入目录含 `/input/case.json`、`/input/task.md` 及若干可读材料（PDF/HTML/TXT/CSV）。不适用：材料缺失且无法从输入恢复；需访问未授权数据库或需外部网络才能取回唯一证据的题目（此时改为标注为“证据缺口”）。

调用方式：由平台在 `/skills/weekly-skill` 装载后，对每个案例以“读取 /input → 执行 §2 主流程 → 写入 /app/output/result.json 及可编辑产物”的方式触发。

## 1. 输入、输出与契约

### 输入
- `/input/case.json`：含 case_id、任务说明、材料清单、输出契约字段（output_contract）。
- `/input/task.md`：自然语言任务。
- 材料文件：按实际路径读取，**不得依据文件名或领域标签补造内容**。

### 输出（写入 /app/output/）
- `result.json`：必须包含 case_id 与 output_contract 中所有字段，另含：`status`、`sources`、`evidence_matrix`、`subquestions`、`search_plan`、`tool_log`、`uncertainty`、`change_log`。
- 可编辑产物（若契约要求）：真实渲染的 PDF/PNG 预览。
- 早期先落一个 `status: partial` 的 result.json，随后增量完善。

### 状态取值
`ok` / `partial` / `failed`。partial 必须写明缺失字段与原因；failed 必须写明失败步骤与已产出内容。

## 2. 主流程（六步闭环）

### 步骤 A：盘点输入
1. 读 case.json 与 task.md，列出：研究对象、机制、方法、时间范围、比较关系、证据要求。
2. 列材料清单：路径、类型、可读性。**读实际内容**，记录字节数/页数级别的事实（如“3 段”“表 2 行”），不推断未读部分。
3. 若某材料缺失或解析失败，登记到 uncertainty，不假装存在。

### 步骤 B：问题拆解（子问题树）
输出 `subquestions`，每项：
- `id`、`question`（可独立检索）、`depends_on`（前置 id 数组，可空）、`evidence_required`（需要的证据类型）、`done_when`（停止条件）。
规则：
- 子问题必须能各自对应至少一次检索动作，禁止只把原句改写成关键词。
- 标注依赖：前置问题未定结论时，后继问题只做“预案”，不提前下结论。
- 至少覆盖：研究问题拆解、检索覆盖、证据回链、冲突证据、综合结论、研究空白六类要点。

### 步骤 C：检索边界与纳排台账（本 Skill 的核心）
写 `search_plan.boundary`，明确：
- `sources_allowed`：本次只允许使用的材料集合（逐个路径列出）。
- `time_cutoff`：材料本身的时间上限；超出者不入证据表，仅可作背景并在 uncertainty 标注。
- `include_rules` / `exclude_rules`：逐条可判定的纳排规则（含理由标签：相关性不足/方法不符/时间超界/重复来源/证据层级低）。
- `stop_condition`：每个子问题的停止条件（如“已找到 ≥2 条相互独立且可定位的证据”或“材料已穷尽”）。
- `dedupe_rule`：同一来源多次命中时只登记一次，避免重复检索。
`search_plan.actions` 为有序检索动作，每项：`step`、`subquestion_id`、`query或定位方式`、`precondition`、`expected_output`、`parallelizable`。前置未满足时该动作跳过并记录原因。

### 步骤 D：多步工具调用与记录
对每个动作，往 `tool_log` 追加一条：
`{step, tool, input_params, output_summary, ok/fail, retry, note}`。
- 参数与返回摘要必填；失败要记录错误类型与重试次数。
- 常见失败处置：检索为空→放宽到相邻子问题或登记缺口，不补造；解析失败→改用可读片段并标注；限流/报错→记录并降级为人工核对路径；冲突证据→登记到冲突栏而非取一方；权限不足→标注并转入 uncertainty。

### 步骤 E：证据矩阵与综合
`evidence_matrix` 每行：
`{evidence_id, source_path, locator(页/段/表/行), quote_or_paraphrase, type(fact/inference/uncertain), subquestion_id, supports_conclusion_id, include_reason}`。
- `type=fact` 必须能定位到原文；`inference` 必须写明由哪些 fact 推出；`uncertain` 必须写明为何无法确定。
- 综合结论 `conclusions` 每项含：`conclusion_id`、`statement`、`evidence_ids`、`scope`（适用范围）、`strength`（证据强度：强/中/弱及理由）。
- 冲突证据 `conflicts` 每项：`topic`、`side_a`(evidence_ids)、`side_b`(evidence_ids)、`why_conflict`、`resolution_or_unresolved`。**禁止**把冲突直接写成“尚存争议”而不给双侧证据。

### 步骤 F：不确定性与研究空白
`uncertainty` 分四类：`conflicts`、`bias`、`gaps`、`unknowns`。
- `gaps` 必须注明来源：是检索缺口（材料未覆盖）还是材料内部空白。
- 不越过证据范围扩展结论；未知就写未知。

## 3. 具体示例（示意，非正式案例结果）

输入示意：task.md 要求“比较方法 X 与 Y 在时间 T 内的效果证据”。
- 子问题：Q1 方法X在T内的效果证据（无前置）；Q2 方法Y在T内的效果证据（无前置）；Q3 X与Y的比较（depends_on Q1,Q2）。
- boundary：sources_allowed=[材料路径…]；time_cutoff=T；include_rules=[在T内, 报告效果指标]；stop_condition=每问≥2条独立可定位证据。
- 动作：step1 读材料a定位X段；step2 读材料b定位Y段；step3（前置Q1,Q2满足后）生成比较。
- 证据行示例：`{evidence_id:E1, source_path:…, locator:第2页第3段, quote_or_paraphrase:“…”, type:fact, subquestion_id:Q1, supports_conclusion_id:C1}`。
- 冲突示例：E3 与 E5 在指标方向上相反，登记 conflicts，不取一方。

## 4. 异常处理清单

- 材料缺失/不可读：登记 uncertainty，status=partial，继续其余子问题。
- 检索为空：先放宽到相邻子问题；仍空则登记 gap，不补造。
- 工具报错/限流：记录 tool_log，降级为可读片段核对，标注局限。
- 证据冲突：双侧证据入 conflicts，结论 strength 降级。
- 预算紧张：先保存 partial result.json，再增量补充。

## 5. 交付验收自查

1. result.json 含 case_id 与 output_contract 全部字段，JSON 合法闭合。
2. subquestions 每项都有对应检索动作与停止条件。
3. 每条 conclusion 的 evidence_ids 均存在于 evidence_matrix 且可定位。
4. fact/inference/uncertain 三类分明，未把推断写成事实。
5. conflicts 双侧均有证据；gaps 注明来源。
6. tool_log 可让他人按记录复跑。
7. status 与实际完成度一致，partial 写明缺失项。

## 6. 限制

- 仅在给定材料范围内成立；材料未覆盖的内容不补造。
- 不负责单篇逐句精读、元数据方法学审查、翻译润色（属相邻课题）。
- 未在本 Skill 中内置正式测试案例或预制答案；示例均为示意。