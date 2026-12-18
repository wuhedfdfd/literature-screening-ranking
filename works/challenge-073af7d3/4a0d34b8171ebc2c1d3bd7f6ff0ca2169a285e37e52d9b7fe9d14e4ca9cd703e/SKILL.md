---
name: research-frontier-trend-analysis
description: 面向固定科研案例的趋势与前沿分析 Skill。读取 /input/case.json 与 /input/task.md 后，按检索边界、纳排台账、时间切片、主题归并、代表作、空白判据六步产出可复核 result.json。用于时间趋势、主题演化、代表性工作和研究空白，不包含高风险内容。
---

# 研究前沿与趋势分析 Skill

## 1. 适用条件与不适用
适用：输入为 /input/case.json 和 /input/task.md，任务要求形成时间趋势、主题演化、代表作或研究空白，材料为论文、题录、摘要或可解析 PDF。不适用：无材料、仅要求外部数据库实时检索且未给权限、需要实验验证、高风险生物或武器内容。

## 2. 输入与输出
输入：case_id、research_question、materials、constraints、output_contract。必须读取实际文件，不得依据文件名或标签假设内容。
输出：/app/output/result.json，保留 case_id 和 output_contract 要求字段；同时在 /app/work 保留台账，便于复核。所有结论必须回链 source_id、位置或检索记录编号。

## 3. 建立工作台账
在 /app/work 创建 00_scope.md、01_ledger.md、02_time_series.md、03_themes.md、04_representatives.md、05_gaps.md、06_conflicts.md。每次重要更新追加 change_log。

## 4. 六步主流程
### 步骤0 写范围与口径
在 00_scope.md 写研究问题、纳入排除规则、时间口径、检索边界和完成标准。检索边界必须包含查询词、来源、检索日期、返回数、去重后数、筛后数、纳入数；禁止只取检索结果前若干条代表全貌。

### 步骤1 清点与纳排台账
对所有给定材料编号 D001 起。逐条记录：id、title、year、type、source_path、可获取证据、纳入或排除及原因。排除代码至少包括 DUP重复、NOYEAR年份缺失、OFFTOPIC无关、NOACCESS无法解析、NONRES非研究文献。每排除一条都要写具体理由，不能只给代码。

### 步骤2 时间趋势与分母
先说明时间窗：跨度超过 8 年可用 3 年窗，否则用 1 年或 2 年窗。年份口径优先在线发表年，其次出版年，再次收稿年；若同一文献有冲突年份，记录两个值并在不确定性中说明。统计每个时间窗的 n、total_denominator、占比；年份缺失单独计数，不可填 0。拐点判断需列出前一窗、当前窗、后一窗的绝对数量和可获取总量，区分离散波动与真实抬升。

### 步骤3 主题归并
提取受控词和表面词，保留原文用词并在 03_themes.md 记录映射。同义、缩写、上下位词合并必须写明规则。每条文献可归入多个主题；出现、合并、分裂、衰退判断要给出起止年和证据文献，避免把换一种说法当作新生主题。

### 步骤4 代表作选取
先定入选口径：阶段覆盖、方法首创、结果可核验、证据可得、跨子领域代表性；不能只用总被引排序。每个阶段至少选一篇，记录 stage、source_id、入选理由和局限。若某阶段没有代表作，进入空白或不确定性，不硬选。

### 步骤5 空白判定与冲突
空白分为未解决问题、特定对象或尺度失效、冲突未决。判断空白前必须记录检索边界、补充检索词和排除条件；只有补充检索后仍无直接证据，才能写“未检索到”。没有补充检索只能写“无法确定”，不得升格为研究空白。冲突证据单列，不为了统一而删除任一方。

## 5. 证据类型与结论回链
每个结论编号 C1、C2 起，并标三种证据类型：fact 为原文可定位；inference 为由统计或归并得出的推断，需写推理链条；unknown 为无法验证。结论结构建议为 claim、claim_type、evidence、confidence、alternative。所有数值趋势、主题阶段、代表作和空白主张必须至少有一条 evidence 记录。

## 6. result.json 结构
顶层包含 case_id、status、research_question、outputs、evidence_matrix、uncertainties、change_log。outputs 下包含 time_trend、theme_evolution、representative_works、research_gaps。不得省略原 output_contract 字段，缺失时用 null 并将 status 标为 partial。

## 7. 异常处理
- 检索为空或材料为空：status 用 partial，记录检索边界，不声称空白。
- 年份缺失超过 20%：只描述已知年份，不计算跨期增长率。
- 文献量过大：超过 120 篇时先报告总量，按主题分层抽样并标记 sample，剩余未读文献列为 limitations。
- PDF 无法解析：使用环境提供的解析结果或文本层；失败则标 NOACCESS，不用文件名猜内容。
- 证据互相冲突：保留双方证据，在 uncertainties 记录未决，不自行选边。

## 8. 最小调用示例（示意）
输入：case.json 含 case_id、research_question、material_paths；task.md 要求输出时间趋势、主题演化、代表作和研究空白。
调用：Agent 加载本 SKILL.md，按步骤 0 到 7 执行，工作目录 /app/work，最终写入 /app/output/result.json。
示意输出：result.json 中 time_trend 包含 time_bin、n、total_denominator、evidence；research_gaps 包含 gap_type 和 exclusion_evidence。示例仅供说明接口，不冒充正式案例结果。

## 9. 验收自查
- 趋势是否有年份分母和口径。
- 主题阶段是否有证据行。
- 代表作是否覆盖阶段且理由可说。
- 空白是否有排除证据而非仅“没检索到”。
- 每条结论是否标 fact、inference 或 unknown。