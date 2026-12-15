---
name: literature-data-cleaning
version: 1.1.0
description: 面向科研文献抽取结果的清洗与标准化 Skill。把一批列名混乱、单位不一、含重复与缺失的抽取表，按「规得齐/换得准/合得对/追得回」四步清洗成可统计的数据表，并强制每条结论回链到输入行与原文位置（表头、脚注、字段、片段），把不可确证的项单独列出。适用于 CSV/TSV/XLSX/JSON/JSONL 形式的文献抽取记录，不适用于需要原始实验数据重建或图像判读的场景。
---

# 文献数据清洗与标准化

## 1. 用途与适用条件

把「不同文献、不同抽取工具」产出的表格，规范成同一套字段名、同一数据类型、同一单位，并保留每一条改动的来源与规则编号。

**适用**：输入是可解析的结构化抽取记录（CSV/TSV/XLSX/JSON/JSONL），每行代表一条文献条目或一次抽取，含列名、数值、单位、物质名等字段。
**不适用**：需要从零读取原文 PDF 去补抽取字段；需要判断生物学/化学机制；需要重建原始实验设计。遇到这类情况，在 `gap_table` 中记为 `out_of_scope`。

输入文件位于 `/input/case.json` 与题目给定的材料路径；工作目录 `/app/work`；产出写到 `/app/output`，其中 `result.json` 必须包含原题 output_contract 的全部字段与 `case_id`。

## 2. 输入识别（先做，不要跳）

1. 读取 `/input/case.json`，取其声明的材料路径、任务说明与 output_contract 字段列表。
2. 逐个打开实际文件，**不依据文件名或领域标签假设内容**。记录：文件路径、sheet 名（多表时）、表头所在行号、数据起始行、列数。
3. 建立行身份表。若输入已有稳定主键（如 `row_id`、`id`、`source_line`）就直接沿用；若没有，用「源文件 + sheet + 物理行号」合成 `row_id`，公式为 `<file>:<sheet>:<line>`。后续任何输出都不得丢失该值。
4. 若某文件打不开、编码错乱或为空表：停止对该文件的处理，写入 `gap_table`（类别 `unreadable`），其余文件继续。

表头可能不在第一行，上面可能有多行标题、合并单元格残留、脚注标记。定位表头的方法是：取前 10 行，选「非空单元格最多且后续行类型一致」的那一行作为表头，并把实际行号写进 locator。

## 3. 主流程

### 步骤 A：字段映射（规得齐）

对每个原始列名，按以下顺序判定目标字段：

1. 完全匹配字段字典别名表（见第 6 节）。
2. 归一化后匹配：去掉首尾空白、全角转半角、小写、去掉单位括号内容与 `_`/`-`/空格。
3. 仍未匹配：输出为 `unmapped`，**不猜测**，写进 `gap_table`（类别 `unmapped_field`），并保留原始列名与样例值。

一条原始列只能映射到一个目标字段；两个原始列映射到同一目标字段时，必须给出理由（同义/拆分），否则保留两者并在 `conflict_table` 中记为 `duplicate_target`。

### 步骤 B：单位与格式标准化（换得准）

对每个数值单元格：

1. 拆出「数值 + 单位」。单位可能来自单元格内联、列名括号、或脚注。三者冲突时优先级：单元格内联 > 列名 > 脚注，并把冲突记入 `conflict_table`（`unit_source_conflict`）。
2. 用第 7 节换算表查换算因子。只接受表中显式列出的单位；**表里没有的单位一律不换算**，记入 `gap_table`（类别 `unknown_unit`），原值原样保留。
3. 记录 `original_value`、`original_unit`、`target_unit`、`factor`、`formula`、`converted_value`。`converted_value` 必须由 `original_value` 乘/加因子得到，并写明精度（保留有效数字位数）。
4. 区间值（如 `1.2-3.4`、`1.2~3.4`、`1.2 to 3.4`）按端点分别换算，输出 `[lo, hi]`，同时保留原文串；**不取平均**。
5. 数量级前缀（`k`、`m`、`µ`/`u`、`n`、`p`）先解析为指数，再与基本单位组合查表。
6. 数值不可解析（含文字、`N/A`、`—`、空）时保持空缺，记入 `null_table`（类别 `not_reported`），**不填 0、不插值**。

绝不改动 `original_value`；转换结果写在独立列。

### 步骤 C：去重与同义归一（合得对）

1. 判定键：默认用「物质名归一 + 指标名归一 + 单位归一 + 条件字段」。条件字段指文献、实验批次、样本来源、处理条件等；**若输入中不存在任何条件列，不得假设它们相同**，此时只在「同一源文件同一 sheet 内」做比较。
2. 物质名归一：去除大小写、空格、连字符、希腊字母与常见缩写差异（缩写表见第 8 节）。归一后相同才视为同一物质。
3. 两条记录判定键相同且数值在声明精度内一致 → `duplicate_record`，输出合并建议，保留全部 `row_id`。
4. 判定键相同但数值不一致，且不构成同一物质同一实验 → `distinct_experiment`，**不合并**，写入 `conflict_table`（类别 `value_conflict`），标注需人工确认。
5. 任何合并都必须输出 `merge_evidence`：判定键、各 `row_id`、归一前后名称。

顺序稳定性要求：按 `row_id` 升序作为唯一 tie-break，保证同输入重复运行结果一致。

### 步骤 D：证据核对与回链（追得回）— 本版新增

在主结果产出后，逐条执行核对，并把结果写入两个字段：

1. 为每个被改动的值生成一条 `change_record`：`{row_id, field, original_value, original_unit, final_value, final_unit, rule_id, locator, status}`。
   - `rule_id` 指向第 6/7 节的规则条目编号。
   - `locator` 必填，结构为 `{file, sheet, header_row, column, snippet}`。`snippet` 是该值的原文片段（截断到 120 字符内），不得改写。
   - `status` 取 `converted` / `normalized` / `unchanged` / `not_confirmed`。
2. 生成 `gap_table`，逐条记录以下五类「无法确证」情形，每类都要有 locator：
   - `header_missing`：表头行缺失或列名与内容不符。
   - `footnote_unit`：单位只在脚注中出现，或脚注与列名单位不一致。
   - `ambiguous_value`：同一串可被两种方式解读（如 `1,234` 是千分位还是两个值；`1.2e3` 是否为科学计数）。
   - `unknown_unit`：换算表中不存在该单位。
   - `info_missing`：做出该结论所必需的信息在输入中不存在。
3. 冲突裁决分界：**字面换算**只按换算表执行，不做科学判断；**科学冲突**（同一物质同一指标在不同文献中数值量级矛盾）一律不裁决，写入 `conflict_table` 并要求人工确认。
4. 任何一条结论如果找不到 locator，就不能进入主结果表，只能进入 `gap_table`。

### 步骤 E：输出与自检

写出 `/app/output/result.json`，包含原题 output_contract 全部字段，外加 `change_record`、`gap_table`、`conflict_table`、`null_table`、`merge_evidence`。

自检清单（逐条打勾，写进 result.json 的 `self_check`）：

- [ ] 每一行输入都有对应 `row_id`，且未在输出中丢失。
- [ ] 主结果中每个数值都能由 `original_value` 与 `rule_id` 复现。
- [ ] 缺失值保持空缺，未出现 0 或插值。
- [ ] 未映射列、未知单位、歧义值均在 `gap_table` 中且带 locator。
- [ ] 合并建议均带 `merge_evidence`，且未把不同条件合并。
- [ ] 同输入重复运行，去重与归一结果一致。

## 4. 交付与状态

- 运行状态取 `success` / `partial` / `unreadable` / `out_of_scope`。
- `partial` 必须写明：哪些文件未处理、哪些字段未映射、哪些单位未换算、人工接管位置在哪。
- 早写盘、增量改进；不要等到全部跑完才写第一次结果。

## 5. 失败处理

| 情形 | 处置 |
|-|-|
| 文件打不开/编码错乱 | 该文件记 `unreadable`，继续其余文件 |
| 空表（无数据行） | 记 `empty_table`，不产出主结果行 |
| 表头无法可靠定位 | 记 `header_missing`，用列序号作临时列名，明确标注 |
| 单位表里没有 | 原值保留，记 `unknown_unit` |
| 数值含统计符（`±`、`(SD)`） | 拆出中心值与离散度两个字段，不丢弃 |
| 同义冲突无法判定 | 记 `conflict_table`，不合并 |
| 时间/预算不足 | 先写 result.json 骨架 + 已完成的 change_record，标 `partial` |

## 6. 字段字典（可增删，规则编号即引用点）

| rule_id | 目标字段 | 别名（归一化后） | 备注 |
|-|-|-|-|
| F-01 | substance | substance, compound, material, analyte, 物质, 化合物, 成分 | 归一化见第 8 节 |
| F-02 | metric | metric, parameter, indicator, variable, 指标, 参数 | |
| F-03 | value | value, result, measurement, mean, 数值, 测量值 | 数值型 |
| F-04 | unit | unit, units, 单位 | 单独成列时优先于列名括号 |
| F-05 | condition | condition, treatment, group, 条件, 处理 | 去重判定键的一部分 |
| F-06 | source | source, reference, citation, doi, 文献, 来源 | 用于来源覆盖报告 |
| F-07 | sd | sd, stdev, std, 标准差 | 与 value 分离 |
| F-08 | n | n, count, samples, 样本数 | 整数 |

规则优先级：精确别名 > 归一化别名 > 未映射。同一列命中多条时取 rule_id 最小者，并把候选全部记入 `conflict_table`。

## 7. 单位换算表（只列这些，未列即不换算）

| rule_id | 原单位 | 目标单位 | 公式 | 说明 |
|-|-|-|-|-|
| U-01 | mg | g | v / 1000 | |
| U-02 | µg, ug, mcg | mg | v / 1000 | |
| U-03 | g | kg | v / 1000 | |
| U-04 | mL | L | v / 1000 | |
| U-05 | µL, uL | mL | v / 1000 | |
| U-06 | mol/L | mmol/L | v × 1000 | |
| U-07 | % | 无量纲分数 | v / 100 | 保留原文百分比 |
| U-08 | mg/L | µg/mL | v × 1 | 数值不变，仅换写法 |
| U-09 | ppm | mg/L | v × 1 | 仅在水溶液且密度=1 时；否则记 `ambiguous_value` |
| U-10 | g/mL | kg/L | v × 1 | 数值不变 |

复合单位（如 `mg/kg·d`、`µmol/m²·s`）按 `/` 与 `·` 拆成基本单位分别查表；任一部分未列出，整个单位记 `unknown_unit`，不部分换算。

## 8. 同义词归一表（示例，可按数据扩充）

| 规范名 | 可接受写法 |
|-|-|
| 乙醇 | ethanol, EtOH, 酒精 |
| 葡萄糖 | glucose, D-glucose, 血糖（仅在指标为浓度时） |
| 温度 | temperature, temp, T |
| 浓度 | concentration, conc, c |

归一规则：转小写、去首尾空白、去 `-`/`_`/空格、希腊字母转拉丁。查表命中即替换为规范名；未命中则保留原文并记 `unmapped_synonym`。

## 9. 最小调用示例（示意，非正式结果）

输入（示意）：

```csv
sample,Param,Result,Units,Note
S1,Glucose,1.2,mg/mL,footnote: dry weight
S2,glucose ,1200,µg/mL,
S3,Glucose,"1.0-2.0",mg/mL,
```

调用：按第 2 节定位表头（第 1 行），按第 6 节映射得 `substance`/`metric`/`value`/`unit`，按第 7 节 U-08 与 U-02 换算，按第 3-D 节生成 change_record 与 gap_table。

示意输出片段（标注为示例）：

```json
{
  "change_record": [
    {"row_id": "in.csv::2", "field": "value", "original_value": "1200", "original_unit": "µg/mL", "final_value": "1.2", "final_unit": "mg/mL", "rule_id": "U-02", "locator": {"file": "in.csv", "sheet": null, "header_row": 1, "column": "Result", "snippet": "1200,µg/mL"}, "status": "converted"}
  ],
  "gap_table": [
    {"row_id": "in.csv::1", "category": "footnote_unit", "detail": "单位来源为脚注 dry weight，与列名 Units 单位不同", "locator": {"file": "in.csv", "sheet": null, "header_row": 1, "column": "Note", "snippet": "footnote: dry weight"}, "action": "require_human_confirmation"}
  ]
}
```

## 10. 边界与维护

- 换算表、同义词表、字段字典都是数据文件，可被替换；替换后 rule_id 必须保持稳定或新增不复用。
- 不提供生物学判定、剂量外推、机制解释。
- 同一输入重复运行必须得到相同的去重与归一结果；顺序由 `row_id` 升序保证。
- 若材料本身自相矛盾（同物质同指标量级不同），只报告，不裁决。
