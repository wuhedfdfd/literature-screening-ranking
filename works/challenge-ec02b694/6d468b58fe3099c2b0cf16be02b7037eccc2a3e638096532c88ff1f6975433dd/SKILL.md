---
name: bounded-parameter-optimization-advisor
description: 面向有限参数域的实验参数优化建议 Skill。读取 /input/case.json 与 task.md，构建约束账本，基于组织方给定的资源/价格/预约合同与 3 个版本化候选方案，输出可执行的参数方案、响应指标口径、搜索策略、成本权衡、风险与异常处置。仅做计划推演，不声称真实实验、真实报价或安全批准。
---

# 有限参数域实验参数优化建议（bounded-parameter-optimization-advisor）

## 0. 用途与边界

本 Skill 用于：给定研究目标、有限参数域、设备/材料/安全约束、资源与价格合同、3 个版本化候选方案，产出一份**可执行、可复核、有停止判据**的实验参数建议。

**明确不做的事**：
- 不声称任何真实实验室、真实供应商报价、真实安全审批或未来实测响应。
- 不凭领域标签补造数据；一切数值以 `/input/case.json` 和原论文/材料为准。
- 不在缺少约束来源时给出"看起来可行"的精确值；缺失即标注缺失。

**逻辑场景默认语义**：所有推荐值都是**计划推演**，状态标记为 `planned`，除非 case.json 明确给出该值已被批准/已实测。

## 1. 输入

| 来源 | 路径 | 作用 |
|-|-|-|
| 案例主输入 | `/input/case.json` | 任务说明、参数域、约束、资源/价格合同、候选方案 |
| 任务要求 | `/input/task.md` | 输出契约、评分关注点 |
| 环境清单 | `environment/resources.yaml` | 可用预装工具 |

**读取纪律**：先读实际文件再判断来源。若 case.json 字段名与本文档示例不同，以文件实际结构为准，并把映射写进 `result.json` 的 `field_mapping`。

### 建议的输出契约字段（以 task.md 为准，缺失则按此降级）

```
case_id, status, plan{hypothesis, variables[], controls[],
steps[], parameters[], resources{}, criteria{}},
evidence[], constraint_ledger[], cost_model{},
search_strategy{}, risks[], confirmations[],
uncertainty[], change_log[], limits[]
```

## 2. 主流程（七步，缺一步则整体降级）

### 步骤 1：抽取约束账本 constraint_ledger

先核对 `/input/case.json`、`/input/task.md` 是否实际存在。任一文件缺失或不可解析时，先写到 `/app/output/result.json`，将 `status` 置为 `partial` 或 `failed`，并把缺失的文件名、无法读取的原因写入 `limits[]`，不得虚构结构或值。`field_mapping` 必须记录实际字段名到结构化字段的映射，而不是默认沿用文档示例字段名。文件可读后才从 case.json 逐条抽取每个参数的：下界 `lo`、上界 `hi`、步进 `step`、单位、来源引用、互斥/耦合关系、安全阈值。

规则：
- `lo/hi/step/unit` 任一缺失 → 该参数标记 `incomplete`，不得对它给精确推荐值，只给区间或"需确认"。
- 一个参数的推荐值必须同时满足 `lo ≤ v ≤ hi` 且 `(v - lo) % step == 0`（对离散域）。
- 记录来源：`source_ref` 指向 case.json 的具体字段路径或原文位置。

### 步骤 2：定义响应指标

对每个响应指标写清：名称、单位、测量方法、可接受波动、口径边界（单次/均值/批次）、来源或假设标记。
没有测量方法的响应指标，标记 `method_missing`，只作为参考不进入优化目标。

### 步骤 3：成本模型 cost_model

只用组织方给定的价格/机时/预约合同，逐项列出：单位成本、单位、计价基数、上限预算。
计算：候选方案的成本 = Σ(用量 × 单价) + 机时费等。
若价格缺失 → 该成本项标 `unknown`，总成本给出**下界**并声明不完整。

### 步骤 4：三版方案差分

对 case.json 中每个版本的候选方案，逐参数比较与约束账本的符合性：

表格化输出每版：越界参数、步进违规、互斥冲突、缺失约束、成本、覆盖的响应指标。
结论必须能回答：**哪一版最接近可行，差在哪里。**

### 步骤 5：搜索策略 search_strategy

在网格、序贯设计、分阶段筛选之间选择，理由必须与参数域大小、成本、约束耦合挂钩。必须写明：
- 初始点选法（例如：各参数中值 / 历史最优附近 / 约束边界内均匀铺点）
- 每轮补点规则（利用上一轮结果如何调整）
- **停止判据**（至少一条可判定的：预算耗尽 / 响应波动小于阈值 / 连续 N 轮无可行改进 / 约束冲突无法消解）
- 收敛依据与不确定度披露方式

### 步骤 6：风险与异常处置

必须覆盖以下场景并给出**判定条件 + 处置动作**：

| 场景 | 判定条件 | 处置 |
|-|-|-|
| 无可行解 | 约束交集为空 | 终止并列出冲突对，标 `terminated` |
| 约束冲突（如目标温度 > 材料耐温） | 参数上界 < 目标下界 | 降级到边界值，标注需专家确认 |
| 数据缺失 | 关键参数缺 `lo/hi` | 只给区间，标 `partial` |
| 设备报错 | 推荐值超设备量程 | 回退到量程内最近可执行点 |
| 指标互相矛盾 | 两响应指标改进方向冲突 | 列出帕累托候选，交人工裁决 |
| 权限/预约不足 | 机时合同不足 | 缩减搜索轮次并声明 |

每条风险给：`id`、`trigger`、`action`、`status_after`。

### 步骤 7：确认项 confirmations

安全、伦理、设备可用性、专家确认项单列。**未确认项绝不出现在 `parameters[].status=confirmed` 中**，只能是 `planned` 或 `needs_confirmation`。

## 3. 输出写入

- 主结果写 `/app/output/result.json`，UTF-8，必须闭合。
- 保留 `case_id`、`status`（`complete`/`partial`/`terminated`/`failed`）。
- 失败或部分完成时，先落盘 `partial` 结果再增量改进，不编造缺失数据。
- 附 `change_log`：每轮改动改了什么、为什么。
- `limits[]`：明确本结果不能证明什么（例如"未做真实实验验证"）。

## 4. 最小调用示例（示意，非正式案例结果）

输入片段（示意）：
```json
{"case_id":"demo-1","parameters":[{"name":"T","lo":20,"hi":80,"step":5,"unit":"C"}],
 "resources":{"machine_hour":{"price":10,"unit":"USD/h"}},
 "candidates":[{"v":"a","T":95},{"v":"b","T":60}]}
```

调用：读取 case.json → 建约束账本 → 版本差分 → 产出 result.json。

示意输出片段（`planned`，非实测）：
```json
{"case_id":"demo-1","status":"partial",
 "constraint_ledger":[{"param":"T","lo":20,"hi":80,"step":5,"unit":"C","source_ref":"parameters[0]"}],
 "diff":[{"version":"a","violations":["T=95 > hi=80"],"feasible":false},
          {"version":"b","violations":[],"feasible":true}],
 "search_strategy":{"method":"grid","stops":["budget_exhausted","no_improve_3_rounds"]},
 "limits":["未做真实实验验证，全部为计划推演"]}
```

## 5. 交付验收自查

1. 每个推荐值都在约束账本的 `[lo,hi]` 内且合法？
2. 每个响应指标有单位、方法与可接受波动？
3. 成本项用组织方给定价格、口径一致？
4. 三版方案都做了差分并给出越界原因？
5. 停止判据可判定？
6. 无可行/冲突/缺失/报错/矛盾/权限不足都有处置？
7. 所有未确认项都标了状态，没有把计划写成事实？
8. `result.json` 是闭合 JSON 且带 `case_id`？

任一条不满足 → 降级为 `partial` 并在 `limits[]` 说明。
