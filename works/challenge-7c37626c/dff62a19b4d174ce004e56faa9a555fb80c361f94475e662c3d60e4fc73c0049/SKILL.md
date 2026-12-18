---
name: formula-evidence-reader
description: 科研材料公式解析与数学推理 Skill；读取 /input/case.json、task.md、实际 PDF 与 XML artifacts，输出可复核结构化结果，每个公式、变量、数值和推导步骤回指原文或 source-id；对单位、分母、冲突和缺失显式标注。
---

# 科研公式解析与数学推理 Skill

## 0. 目标
把固定科研案例中的公式、变量、推导和数值结果转化为可复核的结构化结果，并把每个关键结论定位回原文或原始 XML。不得生成预置答案，不得把缺失数据填 0，不得把常识推断写成原文定义。

## 1. 输入与输出
- 固定输入：/input/case.json 与 /input/task.md；实际材料按题面提供。
- 工作目录：/app/work；最终交付：/app/output/result.json。
- result.json 必须包含 case_id 和 task.md 中 output_contract 声明的全部字段，并附加 meta.status、meta.sources、meta.uncertainty、meta.change_log。
- 只处理题目给定材料；找不到对象就输出 partial 或 insufficient_evidence，不反推。

## 2. 步骤 A：读任务与契约
1. 解析 case.json 和 task.md，记录 case_id、全部材料相对路径、output_contract 每个字段。
2. 明确本次要求属于哪一类：公式转 LaTeX、变量表、推导说明、数值核验、结果复核、知识结构化或组合任务。
3. 若 output_contract 有模板，严格按其字段返回；若字段名冲突，优先保留原 output_contract 字段。

## 3. 步骤 B：材料清单与优先级
| 材料 | 用途 | 证据定位 |
|---|---|---|
| artifacts/publisher-source.xml | 第一优先原始公式 XML | source-id、XML 路径、公式编号 |
| artifacts/source-formulas.xml | 公式节点派生子集，作目录但非答案 | source-id |
| PDF 论文 | 文本、图表、页码、段落、表头脚注 | 页码、段落、图、表 |
| 其他文本材料 | 情境、参数、指标口径 | 文件路径与定位 |

- 若 XML 存在：优先从 XML 还原 MathML 公式；PDF 只用于上下文、图表定位和表格数值。
- 若 XML 不存在或为空：只能就 PDF 中明确可读的公式和数值工作；不得假定 publisher XML 内容。
- source-formulas.xml 只是公式节点目录，不等同于线性化答案或完整推导，不能直接作为最终答案复制。

## 4. 步骤 C：公式解析
对每个目标公式：
1. 找到 XML 节点或 PDF 原文公式位置。
2. 结构保持：MathML 的 mfrac 转为分子/分母两层，msup/msub 转为上标/下标并加花括号，mroot/msqrt 保留根号层级，mrow/mfenced 保留括号层级，mi/mn/mo 不合并、不丢项、不改变希腊字母。
3. 保留公式编号或标签；若 XML 有 source-id，必须在 evidence 中写该 ID，不能只用页码。
4. 对每个变量至少记录：symbol、definition、unit、range 或值、evidence_type、source_locator。evidence_type 只允许：原文定义、上下文推断、常识补充、无法判断。
5. 若变量单位缺失，写 unit: not reported；不得用常规单位补齐后冒充原文。
6. 复杂上下标、矩阵、向量、分段函数要结构化记录；分段函数需保留每段条件和编号。

## 5. 步骤 D：表格、图注、脚注核验
- 读表头和单位行，记录每列单位、数值分母或比例基期。
- 读脚注中的显著性、口径、排除条件；这些是数值结论的必要边界。
- 表格数值与公式变量相互引用时，同时保留表格定位与公式定位。
- 若表头或单位缺失，必须在结果中标注 table header or unit unavailable，不得按常识命名。

## 6. 步骤 E：推导与推理
当题目要求推导时：
1. 每一步写清：目标、依据公式或定理、所用假设、近似、边界条件、引用定位。
2. 跨公式引用要列依赖，例如 step3 依赖 eq.2 和 table1。
3. 代数变换尤其注意域保持：约分、开方、两边除以变量时记录变量非零、符号或区间。
4. 无法推出或文献未给步骤时，写 insufficient_evidence 并说明缺失对象，不编造中间步骤。

## 7. 步骤 F：数值核验
对可复算公式：
1. 检查是否具备全部输入：公式、每个变量值、单位、适用条件。缺一时输出条件缺失。
2. 单位统一后再代入，给出中间计算值、最终结果与原文报告值。
3. 若复算与原文不一致，返回 conflict 与两条定位；若原文没有可复算数据，返回 insufficient_evidence。不得把未知填 0。

## 8. 步骤 G：证据表与状态
每个关键结论必须进入证据表或等价数组，至少包含：
- claim：结论内容。
- source_locator：case_id、文件、页码或段落、公式编号或 source-id、表图编号。
- evidence_type：原文定义、上下文推断、常识补充、无法判断。
- status：verified、partial、conflict、insufficient_evidence。

状态不是 verified 时，必须在 meta.uncertainty 说明原因和可人工接管位置。冲突项保留所有冲突来源，不替材料选择正确版本。

## 9. 失败处理
- XML 解析失败：返回 partial，source_locator 改用 PDF 原位置，并注明 XML parse failed; fallback to PDF visual or textual check only。
- source-id 悬空：如果 source-formulas.xml 的 source-id 在 publisher-source.xml 中找不到对应节点，不要强行关联，标 conflict 或 unresolved。
- PDF 公式截断或模糊：只提取可辨识部分，其余写 unrecognized。
- 缺材料或权限不足：status 写 failed 或 partial，result.json 仍要包含 case_id 和空字段或部分字段，不能消失。
- 先在工作目录保存 draft 和 evidence 中间文件；每完成一个案例至少保存一次，避免超时丢失。

## 10. 最终自查清单
1. 是否确实读取 /input/case.json 和 task.md，并复制 output_contract？
2. 每个公式、变量、数值、推导步骤是否都有定位？
3. 单位、分母、表头脚注是否列举？
4. 冲突和缺失是否显式标注？
5. result.json 是否包含原始字段、case_id、status、sources、uncertainty、change_log？
6. 是否避免把 source-formulas.xml 当作完整答案，避免填入预置解答和未知 0？

## 11. 最小调用示例（示意，非正式案例结果）
输入：/input/case.json 的 materials 含 artifacts/publisher-source.xml；output_contract 要求 answer 和 evidence；task.md 要求从 XML 提取一个公式并给出变量表。

调用方式：Agent 读取 case.json 和 task.md，按第 3 至 8 节执行。

示意输出：case_id=demo；answer 含 latex=F/m=a 与 source_id=eq.demo.1；evidence 记录 F 的单位未报告且 status=insufficient_evidence；meta.status=partial。该示例只说明接口，不冒充正式案例结果。