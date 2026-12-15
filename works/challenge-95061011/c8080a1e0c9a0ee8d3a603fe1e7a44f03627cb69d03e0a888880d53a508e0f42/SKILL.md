---
name: multi-doc-evidence-guard
description: 面向多篇科研论文的比较与整合技能。读取 /input/comparison-workorder.json 与语料原文，统一字段定义，逐格抽取带 source_document_id/paragraph_id 与逐字证据的比较矩阵；在汇总定量结论前先做任务、指标、单位、材料、污染物、预算的二级可比性守卫，非可比与未报告条件一律记录不合并；输出 result.json、matrix.csv、evidence_cards.json 与 conflicts.md，异常与不确定项显式标注，支持人工接管。
---

# 多文档比较与整合：证据闭合与对齐守卫

## 1. 用途与适用条件

本技能用于“同一研究问题下多篇真实论文”的可复核比较。典型输入是 `/input/comparison-workorder.json`（比较工单：论文清单、比较字段、问题边界、输出契约），以及对应语料原文（PDF 或其抽取文本）。输出为统一字段的比较矩阵、证据卡片、冲突说明与结构化结果文件。

适用：
- 论文集合已给定，字段需要跨论文对齐；
- 需要区分“一致 / 部分一致 / 冲突 / 不可比”；
- 结论必须能回到论文的具体段落。

不适用：
- 单篇论文摘要式总结（不满足多文档比较要求）；
- 无原文、仅有二手摘要或指标数值来源不明；
- 要求的对齐信息在原文中确实未报告（此时输出 unreported，不补造）。

## 2. 输入与输出契约

输入优先级：`/input/comparison-workorder.json` > `/input/task.md` > 语料文件本身。若工单与 task.md 冲突，以工单为准并在 `limits` 中记录冲突。

必须读取实际文件，不能依据文件名字段或领域标签假设内容。任何提取到的值必须能指到具体文档与段落。

主输出（写至 /app/output）：
- `result.json`：包含工单要求的全部 output_contract 字段与 `case_id`；含 `status`、`sources`、`uncertainty`、`change_log`。
- `matrix.csv`：一行一篇论文，列为统一字段，每格采用 `值 | 单位 | source_document_id | paragraph_id | quote` 形式（CSV 中以分隔符转义，保持单格可解析）。
- `evidence_cards.json`：每条关键结论一张卡片，含 claim、direction、strength、supporting_quotes[]（doc+para+quote）、counter_quotes[]、comparability。
- `conflicts.md`：冲突或部分一致项的归因说明（样本/方法/条件/指标四类）。

运行状态取值：`success` / `partial` / `unanswerable` / `refused`。异常必须写明原因与人工接管位置。

## 3. 统一字段定义（字段字典）

对工单指定的每个比较字段，先落一份字段定义，再逐篇抽取：

| 字段组 | 统一字段 | 取值规则 |
|-|-|-|
| 对象 | study_object | 研究对象/材料/污染物，按原文命名，勿泛化 |
| 数据 | dataset, dataset_version, sample_size, split | 数据集名称与版本、样本量、划分方式；版本未知写 unknown |
| 方法 | method, baseline, conditions | 方法设置、基线模型、实验条件（温度、剂量、时间等） |
| 指标 | metric, metric_unit, metric_direction | 指标名、单位、方向（越大越好/越小越好） |
| 结论 | main_conclusion, relation_strength | 结论方向与关系强度（显著提升/无显著差异/下降等） |
| 局限 | limitations | 作者自述或可从条件推断的局限 |
| 预算 | budget | 若有成本/预算口径，记录值与单位 |

每个字段在抽取时同时记录：值、单位、来源文档 ID、段落 ID、逐字原文片段。单位缺失写 `unreported`，不推断。

## 4. 主流程

1. **读取与自检**：解析工单与语料，列出实际文档列表。若某个工单论文缺失或解析为空，标为 `parse_failed` 并继续处理其他文档。
2. **字段落定**：输出字段字典副本，逐字段给出取值规则与允许的单位集合。
3. **逐篇抽取**：对每篇论文按字段组抽取，逐格记录 source_document_id、paragraph_id、quote。找不到时写 `unreported`，不跨文档借值。
4. **一级对齐（字段级）**：把各论文取值映射到统一字段；映射不确定时保留原值并标记 `mapping_uncertain`。
5. **二级对齐（可比性守卫）**：在汇总定量结论前，逐对比较 task、metric、metric_unit、study_object、pollutant、budget。任一项不一致且无法归一，则标记 `noncomparable`，并写明不一致项。不可将不同数据集或不同污染物合并求平均。
6. **结论一致性判断**：仅在同一可比子集内比较结论方向与强度，得出一致 / 部分一致 / 冲突。冲突时按样本、方法、条件、指标之一或多项归因，每条归因都要引用两侧原文。
7. **证据卡与冲突说明**：生成 evidence_cards.json 与 conflicts.md。
8. **自查**：抽查至少 3 个单元格（不足时全查），确认 quote 能在原文定位；核对每个数值附带单位与口径；确认 noncomparable 与 unreported 未被写成事实。

## 5. 决策规则（关键取舍）

- 值缺单位 → 记 `unreported`，不做单位换算。
- 两论文指标名相同但口径不同（如不同时间窗、不同阈值）→ 记为 `metric_mismatch`，不合并。
- 数据集版本不同 → 标 `dataset_mismatch`，只做定性并置，不做数值池化。
- 污染物或材料不同 → 标 `object_mismatch`，禁止跨类比较强度。
- 结论冲突且找不到条件解释 → status 记为 `partial`，在 uncertainty 中显式说明无法归因，交人工。
- 同一论文多版本 → 保留版本标识，逐版本抽取，不静默去重。
- 论文主题不相关 → 记为 `out_of_scope`，不纳入矩阵内比较，但保留在 sources 记录中。
- PDF 解析失败 → 记 `parse_failed`，报告可人工接管的页/文件位置。

## 6. 最小调用示例（示例，不是正式结果）

合成示例中，工单要求比较三篇论文的去除率、样本量和结论。三篇的段落分别为 A/p1“材料甲对 X 的去除率为 75%”、B/p2“材料甲对 X 的去除率为 0.80”、C/p3“材料甲对 Y 的去除率为 90%”。假设工单另附定义，明确 B 为比例且 A、B 的其余条件相同。

1. 将每份材料按原始段落编号建立索引。逐字段查找原句，在该篇文本中回查短引文，保留原值和换算依据。矩阵一格可记 `75 | % | A | p1 | 材料甲对 X 的去除率为 75%`。三篇样本量都未给出，分别标 unreported。
2. 依次检查 A/B、A/C、B/C。仅当定义、对象、测量时点和分母一致时换算。B 为 0.80×100%=80%，保留原始 0.80。A/B 描述性差值为 5 个百分点，缺少样本量与不确定性，不能判断显著性。C 因对象不同，和前两篇均不可比。
3. 按工单字段输出矩阵。CSV 用双引号包住含逗号、双引号或换行的单元格，内部双引号写两次。每个数值结论的证据卡至少列出比较双方的文档、段落和引文。将 C 的不可比原因写入冲突说明，禁止将不可比描述成结论相反。
4. 回读矩阵和证据卡，逐条核对单位、原文和算式。对同方向但强度不明的结果保留限定。缺少任一必要条件时撤销该比较并记入 uncertainty。只交付实际契约允许的文件。

## 7. 依赖与资源

- 仅使用环境已提供的 Python 与 PDF 解析工具；若某工具不可用，直接使用纯文本抽取，不假设其存在。
- 直接按第 3–6 节处理材料，记录所用工具与版本。没有可读文本时标记 parse_failed，不从文件名猜测。

## 8. 异常处理与人工接管

| 异常 | 处置 | 接管位置 |
|-|-|-|
| PDF 解析失败 | 标 parse_failed，跳过该文档字段抽取 | 人工确认页范围后重跑 |
| 图表数值不可读 | 标 unreported，不推测 | 人工读图后补值 |
| 论文主题不相关 | 标 out_of_scope 并保留来源 | 人工确认是否纳入 |
| 同论文多版本 | 逐版本保留 | 人工指定主版本 |
| 结论冲突无法归因 | status=partial，写入 uncertainty | 人工做条件判断 |

## 9. 交付验收

一次合格运行应满足：
- result.json 字段齐全，含 case_id、status、sources、uncertainty、change_log；
- matrix.csv 每个非 unreported 值都带 unit、source_document_id、paragraph_id、quote；
- 每个 noncomparable 都写明不一致字段；
- 每条冲突结论都在 conflicts.md 有归因与两侧引文；
- 至少 3 个单元格（不足时全查）已完成抽样复核；
- 未测试能力如实标注，不编造分数或来源。
