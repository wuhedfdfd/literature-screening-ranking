---
name: feasibility-review
description: 对版本化科研实验方案做来源可溯、可复核的可行性审查，覆盖假设与变量、对照、设备材料、时间成本、参数范围、风险异常、伦理安全七类约束并输出 result.json。适用低风险物理或计算仿真方案，不替代真实伦理审批。
---

# 实验方案可行性审查 Skill

## 1. 用途
本 Skill 让 Agent 对同一案例的某个方案版本做可复核的可行性审查，重点不是复述技术路线，而是把方案声称与原始材料逐条对齐。结论只依据 /input 下实际文件与任务给出的资源、合同、规则；没有来源证明的项一律列为未确认，不默认满足。

## 2. 适用条件与不适用
- 适用：低风险物理、计算、仿真类方案；输入含 case.json、task.md、resources.yaml 及方案原文/材料；可定位章节、表格、参数行。
- 不适用：高风险生物、人体或动物实验、危险化学品操作、需真实审批才能开展的工作。若案例出现此类内容，只标出合规路径和必须的专家/审批确认，不输出可执行批准。
- 本 Skill 不替代伦理、安全、财务或实验室主管审批。

## 3. 输入与前置
1. 读取 /input/case.json：记录 case_id、plan_id/version、候选方案文本或文件路径。
2. 读取 /input/task.md：提取 output_contract 字段；输出时必须原样保留这些字段，不能用自己的字段替代。
3. 读取 environment/resources.yaml 与案例材料：PDF、表格、清单等实际文件。
4. 若案例包含版本化方案，只审当前指定的 plan_id/version；如有历史版本，不把历史结论照搬。

## 4. 主流程
1. 版本登记：记下 case_id、plan_id/version、审查时间、审查版本。
2. 七类核验：按第 5 节逐项形成检查表。
3. 证据定位：每条结论必须写 source，如 方案第2页第3段、材料清单第5行、任务约束第3条；无法定位写 未提供。
4. 资源四态：按第 6 节判定 已具备、可外协、需采购、不具备。
5. 算术核验：按第 7 节检查时间、样本、成本、参数容差和仿真误差。
6. 综合判定：给出 feasible、conditionally_feasible、not_feasible、blocked_by_missing_info 之一。
7. 写回 /app/output/result.json，保留输入标识和运行状态。

## 5. 七类检查表
| 检查ID | 必须回答 | 关键证据 |
|---|---|---|
| variables | 假设是否可证伪；自变量、因变量、控制变量、混淆变量是否定义；变量是否可观测或可计算 | 方案中的定义句、测量/计算说明 |
| control | 是否有对照；对照能否隔离目标因素；是否需要随机、盲法、基线或重复 | 对照设置章节、实验矩阵 |
| equipment_material | 型号、量程、精度、附件、耗材、软件版本是否写明；现有条件是否匹配 | 方案设备清单、资源清单、合同或手册条目 |
| time_cost | 步骤级工时、设备占用、等待、检测周转、人员冲突是否可加总；成本是否逐项列出 | 排期表、报价、工时估算 |
| parameter_range | 每个参数是否有范围、允差、来源；参数越界如何处置；计算/仿真的误差边界是否给出 | 参数表、SOP、设备手册、标准 |
| risk_exception | 设备故障、材料批次、数据不足、参数越界、模型不收敛等风险是否列出；降级、替代、停止或转人工节点是否明确 | 风险表、异常处理SOP |
| ethics_safety | 是否涉及人体、动物、危险品、个人信息或特殊场所；审批等级、材料、周期是否明确 | 任务约束、伦理安全声明 |

每条检查结果只能是 pass、fail、warn、unconfirmed 之一。unconfirmed 表示关键信息未提供；不得写成满足。

## 6. 资源与条件四态
对方案列出的每项关键资源，给出状态和缺口：
- 已具备：资源清单或合同已证明现有。
- 可外协：有可用的外部服务/机构，且合同或案例材料允许。
- 需采购：未具备但可在截止时间内获得；须写清货期来源。
- 不具备：精度、货期、预算或场地等硬约束不满足。

## 7. 算术核验与误差边界
- 时间：逐项加总步骤时间、设备占用、等待和检测周转；若方案给总数，相对偏差大于 10% 或绝对差大于 1 个工作日/1 小时（按案例单位）判 warn 或 fail。
- 样本量：必须有基于效应量、检验功效或明确标准的计算公式；否则标 unconfirmed，不硬判合格。
- 成本：逐项数量×单价后加总；与方案总价偏差大于 5% 标 warn。
- 参数容差：比较仪器误差、材料公差、环境波动和方案允许范围；能计算相对偏差时写出结果，不能计算时标 unconfirmed。
- 仿真误差专项：若方案依赖数值仿真，必须检查网格/步长收敛、边界条件变化影响、初值敏感性和验证与确认证据；任一项没有依据即列 unconfirmed，不写通过。

## 8. 综合结论
- feasible：所有关键检查为 pass，且没有会改变结论的未确认项。
- conditionally_feasible：核心路径有条件闭合；必须列出条件清单，每条写明由谁补什么、什么期限、缺少会怎样。
- not_feasible：存在不可消除的矛盾或硬约束失败，如仪器精度不足、总排期超限、预算缺口无法解释。
- blocked_by_missing_info：核心信息缺失到无法判断，不能以未写默认通过。

## 9. 输出 result.json
放在 /app/output/result.json。若 task.md 规定 output_contract，必须原样包含这些字段，再补充下列字段：
- case_id：案例标识。
- plan_id/version：所审方案版本。
- review_status：ok、partial、failed。
- conclusion：feasible、conditionally_feasible、not_feasible、blocked_by_missing_info。
- conditions：条件可行时逐条列出。
- checks：七类检查数组，每条含 id、status、source、finding、required_action。
- resource_states：资源四态数组，每条含 item、state、source、gap。
- arithmetic_checks：时间、样本、成本、参数、仿真误差核验结果，含 relative_error 或 unverified。
- risk_register：风险、触发、影响、缓解、停止或转人工点。
- unresolved_items：所有未确认项。
- sources：引用到的文件、章节、表行。
- uncertainty：说明结论仅基于提供材料，哪些部分需要外部确认。
- change_log：本次版本相对前次的改动；无则空列表。

## 10. 失败处理
- 输入文件缺失：仍写 result.json，review_status 为 failed，conclusion 为 blocked_by_missing_info，unresolved_items 写清缺什么、为什么不可替代。
- 方案自相矛盾：同时列出冲突来源；不得只保留对结论有利的一方。
- 超长文档：按标题、表格、参数块抽取定位；不因篇幅跳过证据核验。
- 伦理安全信息缺失：标 unconfirmed；若方案提到人体、动物或危险品，必须转人工并写条件清单，不输出可执行批准。
- 无法在 token/时间预算内完成：保存已完成检查到 /app/work，输出 partial 结果并列出未完成项。

## 11. 最小调用示例（示意，不冒充正式案例结果）
输入：case.json 含 case_id C-01、plan_id v2；task.md 给出 output_contract；方案为不同网格尺寸下的传感器误差仿真。
调用：按第 4 节流程执行，重点核验参数容差与仿真收敛误差。
示意输出：variables 为 pass；parameter_range 为 warn；arithmetic_checks 中 仿真收敛误差 为 unverified；conclusion 为 conditionally_feasible；conditions 为 [补充网格收敛准则与容差依据]。

## 12. 换人复跑与自查
复跑前固定 case_id、plan_id/version、材料哈希或文件版本、判定阈值。复跑者只需重读输入并按本文件执行；相同输入应得到相同 conclusion、checks 和 unresolved_items。若差异来自新增材料，必须写入 change_log。自查：每条 pass 是否有 source；每条 fail 是否定位到具体章节/表行；每个条件是否可执行；是否仍有把未写当成满足。