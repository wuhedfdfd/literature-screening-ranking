---
name: research-topic-innovation-evaluation
description: 科研选题与创新性评估 Skill，适用于已提供文献/材料的固定案例；把选题拆成可检验问题、已有工作比较、创新点判定、可行性判断，并强制证据回链、冲突登记和边界核查。输入 /input/case.json 与 task.md，输出 /app/output/result.json；不适用于无材料、外部联网检索或高风险实验设计。
---

# 科研选题与创新性评估 Skill

## 1. 用途与触发条件
- 适用：/input/case.json 提供 case_id、研究问题、材料路径/文献对象、输入约束；task.md 提供完成要求。
- 不适用：无任何材料；需要外部实时检索；需读取密钥；高风险生物/物理实验或攻击性操作。
- 运行位置：中间态写入 /app/work；最终实际结果写入 /app/output/result.json；不得伪造来源、正式测试分数或隐藏评语。

## 2. 输入与输出
输入字段：case_id, research_question, materials[], constraints{time_cutoff?, inclusion_exclusion?, output_evidence?}。
输出 result.json 必须包含：
{
 case_id,
 research_question,
 status: ok|partial|failed,
 deliverables: {
   problem_definition: {object, variables, baseline, expected_conclusion, falsifiable_condition, issues[]},
   prior_work_comparison: {nearest_works[], matrix[], uncomparable_reasons[]},
   innovation_identification: {claims[], coverage_rulings[]},
   feasibility: {premises[], bottleneck, sensitivity, conclusion, risks[]}
 },
 evidence_matrix: [{source_id, location, type, extracted_claim, coverage}],
 conflicts: [{source_a, source_b, issue, resolution, status}],
 uncertainty: {material_facts[], reasonable_inference[], undetermined[]},
 boundary_checks: [{item, result, reason}],
 limits: []
}

## 3. 执行流程
Step 0：材料盘点。读取 /input/case.json，列实际文件；对 PDF 做实际解析，不根据文件名或标签猜测内容。若文件无法读取，记录为 material_unavailable，status=partial 并继续。

Step 1：研究问题定义。将问题拆成研究对象、关键变量、比较基线、预期结论、可证伪条件五栏。验收口径：五栏均非空；可证伪条件必须写明“若观察到什么，则不支持或证伪”。
- 判定1（预注册指标不是结论证据）：如果预期结论写成“达到某 AUC/准确率/效果”，将其改写为“以 AUC 是否超过基线 x 为成功条件；未达到则不支持该选题”。不得把计划使用的指标当作已有结论证据。

Step 2：检索边界与纳排。只检索给定材料；每次检索记录检索词、时间截断、命中的 source_id 与位置。无命中写“材料范围内未发现证据”，禁止写“尚无人研究”。纳排台账记录：来源、是否纳入、纳入/排除理由、影响结论的缺口。

Step 3：已有工作比较。对疑似相近工作提取任务、方法、数据、评价方式、结论、来源定位；与本题研究问题逐项比较。相近度排序，标出“无法直接比较”的原因，如数据不可得、评价口径不同、时间窗不同。比较不得只列标题。

Step 4：创新点识别。对每条创新陈述登记原文和主张类型：方法创新、数据创新、场景迁移、结论修正。查重依据必须是材料中已有方法或结论，不是主观判断。裁决为 covered / partially_covered / not_covered。
- 判定2（方法 vs 场景迁移）：如果核心方法、模型结构、损失函数或操作机制未变，只是换到新数据、新病种、新场景，则只能标为“场景迁移/数据创新”，不得标为“方法创新”或“理论创新”。若材料同时给出消融或理论改动证据，才可升格。

Step 5：可行性判断。检查数据、算力、设备、时间、人员能力等前提。每个前提标记：已证实 / 假设 / 未知。选择关键瓶颈，输出条件结论。
- 判定3（瓶颈敏感性）：对瓶颈或最关键前提做一次反向检查——“若该前提不成立，结论是否反转？”。若不知道，只允许写“条件可行”，并列出失败风险；不允许无来源地写“技术路线可行”。

Step 6：证据回链与冲突登记。每条关键判断至少对应一个证据位置；冲突证据必须成对登记并给出选择理由。将输出分为 material_facts（可直接定位）、reasonable_inference（带前提）、undetermined（无法依据材料确定）。不得把推断写成事实。

Step 7：边界核查清单。逐项确认：
1) 是否把“材料范围内未查到”写成“尚无研究”；
2) 是否把指标计划当结论证据；
3) 是否把旧方法换场景写成方法创新；
4) 可行性前提是否全部有来源或标为假设；
5) 比较对象是否真正相近；
6) 冲突证据是否登记；
7) 关键结论是否能回到证据位置。
未通过项写入 boundary_checks，同时修正相应输出。

## 4. 异常与失败处理
- 检索为空：status=partial；输出 limits：“材料范围内证据不足，无法完成创新性覆盖判断”。
- 材料不足或文件损坏：继续完成可完成部分，不可补造文献或数据。
- 证据冲突：登记双方；可判定时给裁决理由，不可判定时 status=unresolved。
- 时间或请求不足：每完成一步保存 /app/output/result.json 的局部版本，确保后续增量改进。
- 输出必须为 UTF-8 JSON；无法满足输出契约时写 status=failed 并给出 limits。

## 5. 最小示例（示意，不作为正式案例答案）
输入示例：
{"case_id":"DEMO-1","research_question":"用 X 模型在 Y 数据上预测 Z 结局是否优于现有评分","materials":["m1.pdf","m2.txt"]}
输出要点：
problem_definition.falsifiable_condition="在材料限定验证集上，X 的 AUC 较现有评分提升小于 0.03 或未显著优于基线，则不支持该选题";
innovation_identification="X 模型结构和损失函数未改变，仅迁移到 Y 数据 → 场景迁移，不标为方法创新";
feasibility="训练需 GPU 或队列字段 m2 未见，前提标为未知；结论为条件可行";
boundary_checks 记录上述三项修正通过。

## 6. 交付验收
四交付齐全；比较矩阵至少含所有纳入材料；每条关键判断有来源或被标为假设；冲突、边界、不确定性齐备；result.json 字段完整且可被独立复核。
