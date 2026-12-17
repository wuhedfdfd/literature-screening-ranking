---
name: experiment-plan-generator
version: 1.0.0
description: 把研究目标转成可排期、可执行、可复核的实验方案。输入 /input/case.json 与 task.md，输出结构化方案 JSON（假设、变量、对照、步骤、设备材料、时间预算、参数范围、风险异常、确认项）。适用于组织方提供的 generate_and_revise_plan 类案例：给定真实科学来源、资源/价格/预约契约、候选方案与有限参数域。不适用于安全/伦理审查结论、文献综述、数据分析建模或论文写作。
---

# 实验方案生成器（experiment-plan-generator）

## 1. 用途与适用条件

把「研究目标」转成实验人员可直接排期的方案。核心是一次只交付最小完整闭环：
目标 → 可检验假设 → 操作化变量 → 对照 → 步骤与设备材料 → 时间/预算 → 参数范围 → 风险与异常 → 确认项。

适用：组织方 `generate_and_revise_plan` 类案例；给定真实科学来源、明确的资源/价格/预约契约、有限参数域与 3 份候选方案。
这里仅处理非生物、低风险的仪器测量与排期。高风险实验、涉及生物操作或需要安全伦理审批的任务交由合格人员评估，不提供实施方案。

## 2. 输入契约

运行目录约定：原始输入在 `/input/case.json` 与 `/input/task.md`；工作目录 `/app/work`；最终产物写 `/app/output`。

必读字段（缺失即按 §7 处置，并写入 `uncertainty`）：

- `case_id`：字符串，原样回填。
- `research_goal`：研究目标原文。
- `materials`：科学来源/材料（可为路径或文本）。须读实际文件，不按标签臆测内容。
- `resource_contract`：设备、耗材、试剂、价格、预约/占用窗口。
- `parameter_domains`：有限参数域（每个参数给候选值或上下界+步长）。
- `candidate_plans`：3 份候选方案（版本化）。
- `output_contract`：要求的输出字段清单与 `case_id` 位置。
- `constraints`：时间窗、预算上限、样本量上下限等硬约束。

先读 `task.md` 确认本案例的输出要求；再读 `case.json`；再按 `materials` 指向读实际来源文件。三者冲突时以 `task.md` 与 `/input` 实际文件为准，并在 `provenance.conflicts` 记录。

## 3. 输出契约

在 `/app/output/result.json` 写一个 JSON 对象，至少含（名称以 `output_contract` 为准，下为默认名）：

```
{
  "case_id": "...",
  "status": "complete | partial | failed",
  "hypotheses": [{"id":"H1","statement":"...","falsified_by":"..."}],
  "variables": [{"id":"X1","role":"independent|dependent|controlled|confounder",
                "operational_definition":"...","measurement":"...",
                "unit":"...","range":{"min":null,"max":null,"step":null},
                "source":"..."}],
  "controls": [{"id":"C1","type":"blank|positive|negative|dose_gradient",
                "excludes":"它排除哪类混杂","matched_on":["X1"],"source":"..."}],
  "steps": [{"id":"S1","action":"...","device":"device_id",
             "consumables":[{"id":"..","qty":null,"unit":".."}],
             "params":{"p":null},"unit":"..","duration_min":null,
             "parallel_group":"g1|null","depends_on":["S0"],"criterion":"..."}],
  "resources": {"devices":[{"id":"..","booked_min":null,"window":".."}],
                "budget":{"items":[{"id":"..","qty":null,"unit_price":null,"subtotal":null}],
                          "total":null,"cap":null,"within_cap":null}},
  "schedule": {"sample_size":null,"total_hours":null,"critical_path_hours":null,
               "batch_plan":[{"batch":1,"steps":["S1"]}]},
  "acceptance": [{"step_id":"S1","metric":"..","threshold":"..","action_if_fail":"..."}],
  "risks": [{"id":"R1","mode":"..","signal":"..","stop_loss":"..","alternative":".."}],
  "provenance": {"sources":[{"ref":"...","locator":"文件+行/章节"}],
                 "assumptions":["..."],"conflicts":["..."]},
  "uncertainty": [{"item":"...","reason":"...","needed_confirmation":"谁/什么条件"}],
  "expert_confirmations": ["安全","伦理","设备可用性","来源规格"],
  "version": {"skill":"1.0.0","generated_at":"由运行时写入","revision_notes":["..."]},
  "changes": [{"from_candidate":"v?","field":"...","old":null,"new":null,"reason":"..."}]
}
```

`status` 语义：`complete` = 六类要素齐全且算术校验通过；`partial` = 有明确缺项（在 `uncertainty` 列明）；`failed` = 输入不可读或关键字段全缺。

## 4. 主流程（六步，逐步可停可存）

每步完成后把中间态写入 `/app/work/stepN.json`，产物写 `/app/output`，早存部分结果。

**S1 目标→假设。** 把 `research_goal` 改写成 1–3 条可检验假设，每条必须写 `falsified_by`（什么观测会否证它）。不得把目标复述当假设。

**S2 假设→变量。** 每个涉及的概念给操作定义（怎么造、怎么测）、`measurement`（仪器+读数方式）、单位、来自 `parameter_domains` 的 `range`、`source` 定位。标 `role`：自变量/因变量/受控/混杂。**每个混杂因素必须至少被一个 `controls` 项匹配掉**，否则回退 S3。

**S3 对照。** 至少一组空白或阴性 + 一组阳性；有剂量关系时给梯度。每项写 `excludes`（排除哪类混杂）与 `matched_on`（与哪组在哪些变量上匹配）。禁止只有一组对照。

**S4 步骤+设备材料。** 每个 step 绑 `device_id`（来自 `resource_contract`）、耗材数量单位、`params`（值必须落在 `parameter_domains` 内）、`duration_min`、`depends_on`、`criterion`（该步的通过判据）。标可替代项与不可替代项（在 `steps[].consumables[].id` 后加 `*` 或加字段 `substitutable`）。

**S5 时间、预算与预约复核。** 对每个候选分别建表，记录每次修订前后的约束余量。
- 按契约统一数量和计价单位，逐项计算数量×单价。若只按整包售卖，按需求量除以包装量向上取整计费。加上设备占用成本后对照预算上限。价格缺失时单列未计价项，不能将未知价格当作零或宣称满足预算。
- 先检查步骤 ID 唯一、前置步骤存在。按依赖拓扑顺序计算最早开始时间，取前置结束时刻的最大值。若仍有无法排入的节点，报告循环或缺失依赖。
- 每台设备按开始时间维护预约区间 [开始,结束)，从最早可用时刻寻找足够长的连续空档。只有设备容量、人员与依赖均允许时才并行。分别列出纯依赖关键路径与含等待的实际总时长，并复查无越窗或冲突。
- 逐项核对候选参数是否在允许集合中，等步长域还要核对相对下限的偏移量能否被步长整除。按组、批次及重复数核算总量，与题定口径的样本数上下限对照。无可行解时报告具体缺口，不放宽硬约束。

**S6 风险+异常+确认项。** 覆盖污染、无信号、重复性差、样本不足等失败模式，每条给 `signal`（可观测判据）、`stop_loss`（何时止损）、`alternative`（替代路径）。确认项只写需要人工/机构确认的内容，不写成已批准事实。

## 5. 候选方案比较与修订

对 `candidate_plans` 的 3 份方案逐项比对（作为对照，不作为答案）：
1. 各自用 S1–S6 的检查项打分，只记「满足/不满足 + 依据定位」。
2. 选或合成 1 份主方案；对每一次相对候选的改动写 `changes` 条目（from/to/reason），保证版本可追溯。
3. 若候选与硬约束冲突（预算超、预约满、参数越界），在 `changes` 写「拒绝该候选及原因」，并给可行替代。

## 6. 输入缺失/冲突的处置

- 无设备参数或预算：按 `resource_contract` 能推出的部分标注，其余进 `uncertainty`，`status=partial`，不编造型号与价格。
- 时间窗与样本量冲突：给出可行区间与代价说明（缩短时长需减少样本量或增加并行组），两条路径都写。
- 依赖不可用（试剂缺货、设备排期已满）：标为不可执行，给替代项或延后窗口，写 `risks.alternative`。
- 来源内容与领域标签不符：以实际文件为准，在 `provenance.conflicts` 记录。

## 7. 失败处理与自查

1. 任何一步失败：写成 `partial` 并把已完成部分落盘，`revision_notes` 记原因；不伪造完成态。
2. 算术校验未通过：先修 `resources`/`schedule` 数值再提交；若无法在预算内修好，标 `within_cap=false` 并在 `uncertainty` 说明。
3. 自查清单（提交前逐项打勾）：
   - [ ] `case_id` 与输入一致；JSON 可解析。
   - [ ] 每条假设有 `falsified_by`。
   - [ ] 每个变量有操作定义、测量方式、单位、范围、`source`。
   - [ ] 每个混杂因素都有对照匹配；≥1 阳性对照。
   - [ ] 每个 step 有 device、params（域内）、duration、criterion。
   - [ ] 用 S5 逐项重算预算、排期、预约与样本量，对照原契约。
   - [ ] ≥4 类风险，各有 signal/stop_loss/alternative。
   - [ ] `provenance.sources` 每条有可定位 ref。
   - [ ] 未确认项都在 `expert_confirmations`/`uncertainty`，未写成事实。

## 8. 具体示例（示意，非正式案例结果）

输入（示意）：
```json
{"case_id":"demo-01","research_goal":"验证某温控条件下样品信号的稳定性",
 "resource_contract":{"devices":[{"id":"D1","window_min":480}]},
 "parameter_domains":{"temp_c":{"min":20,"max":40,"step":5}},
 "constraints":{"budget_cap":2000,"sample_size":{"min":3,"max":12}}}
```
示例按 §4 建表，通过 §7 逐项核对后写入结果。价格与候选等信息不足时，仅列能够核实的部分。
示意输出（片段）：
```json
{"case_id":"demo-01","status":"partial",
 "variables":[{"id":"X1","role":"independent","operational_definition":"恒温台设定并记录",
   "measurement":"D1 读数","unit":"degC","range":{"min":20,"max":40,"step":5},"source":"parameter_domains.temp_c"}],
 "controls":[{"id":"C1","type":"blank","excludes":"基线漂移","matched_on":["X1"]}],
 "resources":{"budget":{"total":null,"cap":2000,"within_cap":null}},
 "uncertainty":[{"item":"设备型号","reason":"契约未给","needed_confirmation":"组织方"}]}
```

## 9. 依赖与版本

- 按本文步骤使用工作表或可用的本地计算工具。记录实际采用的计算方式、单位及输入版本，未做的核验列为待确认。
- 版本 1.0.0；任何规则变更写入 `version.revision_notes` 与 `changes`，保留旧版本以支持对照。

## S5 补充：区组、重复与验证隔离

在完成依赖拓扑与设备预约复核后，增加以下三项通用核查，任何一项未通过都不得进入 S6 的预算通过状态。

1. 区组与重复标识。为每个样本生成唯一标识，格式建议为 `区组ID-重复号`，并写入 steps 的 parallel_group 或 batch_plan。若 design 同时存在区组和重复因素，二者必须分开记录，不能合并为单一编号。逐区组列出设计重复数、实际可执行重复数，并标注重复数不一致的区组。
2. 逐区组样本量对账。按区组计算最小、最大允许样本量，并核对实际样本量。计算方式只使用契约给出的样本量口径；若区组数与重复水平在 parameter_domains 或约束中未定义，不能自行假定等量区组或统一重复数，应写入 uncertainty 并标明需要的确认来源。对任何区组，如果初始样本因污染、无信号或设备故障减少，必须先记录原始损耗数，再计算补组数。补组只能补齐到设计重复数，并单独标注补组来源；不得用补组数替换原始损耗数，也不得把补组后总数当作原始区组样本数。
3. 预算与验证隔离。预算核算只使用初始样本、补组样本和耗材消耗的逐项单位成本。样本量验证或补组需求计算不读取预算总价，也不因预算是否超标改变区组损耗或补组数量。只有前面所有区组与重复核查通过后，才允许把 budget.within_cap 标为 true；若样本量验证未通过但预算已算完，within_cap 留空或标 false，并在 changes 中记录未通过的区组。
