---
name: literature-table-cleaning-trace
description: 对科研文献抽取表进行可追溯清洗，按字段映射、单位换算、重复检测、异常与空缺清单五阶段输出规范化表、规则命中记录和证据定位；所有修改可沿 row_id 和原文片段复核，适用于 CSV、Excel、JSON 及带表头脚注的 PDF 抽取数据。
---

# 文献数据清洗与标准化 Skill（可追溯版）

## 0. 一句话定位
把一批文献抽取记录变成可直接统计的规范表，同时输出每条改动的规则编号、输入行和原文定位；不做无证据填充，不把不同实验或不同物质错并。

## 1. 适用条件
- 输入：/input/case.json、/input/task.md，以及案例给出的数据文件，常见为 CSV、XLSX、JSON Lines、PDF 抽取文本或 Markdown 表。
- 输出：/app/output/result.json，保留原始 output_contract 字段，增加 data、field_map、unit_log、duplicate_log、gap_table、evidence_index。
- 数据特征：真实文献抽取结果，包含表头缺失、同义字段、单位混用、重复录入、缺失值、未知单位、脚注单位等。
- 不适用：需要作者原始实验数据、需要数据库联网或需要真实生物/化学实验才能确认的高风险场景。

## 2. 核心原则
1. 原始值不改写。任何标准化都另存 normalized_value，不覆盖原字段。
2. 证据优先。每个关键结论必须带 locator 和 rule_id。
3. 不推断。缺失、未知单位、歧义、冲突一律进 gap_table，不替代人工裁决。
4. 可复用。字段映射、单位规则、同义词表和合并键写成可增删清单。

## 3. 固定字段与证据模型
### 3.1 行身份
每条输入记录分配 row_id，如 R001、R002；同时保留 source_file、sheet、table_header_row、original_row_index。若同一来源有多个表格，增加 table_id。

### 3.2 locator
每个关键输出携带 locator：
- source_file
- sheet 或 page
- table_id
- column_raw
- canonical_field
- row_id
- quote，原文片段，不超过 80 个字符
- offset，能定位到行时填 original_row_index 或段落号

### 3.3 rule_id
每条规则有唯一编号，例如：
- FM-01 字段映射
- UC-02 单位换算
- DD-03 重复检测
- GP-04 缺失/冲突上报
在变更日志中记录：rule_id、input_value、output_value、formula、status、locator。

## 4. 主流程

### 阶段 A：输入识别与表结构盘点
1. 读取 /input/case.json 与 task.md，确认案例 id、任务类型、材料文件列表。
2. 逐个打开或解析数据文件；若编码异常，先按 UTF-8，再尝试 GB18030，仍失败则整行标记 encoding_error 并继续。
3. 判断是否有表头；若没有表头，不猜列名，将列命名为 col_01、col_02 等，并在 gap_table 记录 missing_header。
4. 识别脚注、单位说明、表格上下文的单位和条件文本，作为该表 table_unit_note 和 table_condition_note。
5. 生成输入盘点表：文件、sheet、行数、列数、表头行、脚注或单位说明是否出现。

### 阶段 B：字段映射与规范化
1. 将原始列名映射到规范字段。规范字段优先使用：substance_name、substance_id、metric、value_raw、unit_raw、condition、source_section、notes。
2. 映射依据写成 field_map：每个映射包含 raw_column、canonical_field、match_type，match_type 为 exact、keyword 或 manual；同时给出 confidence 和 evidence。
3. 同义字段合并要列明同义词表；例如 conc、concentration、浓度 可映射为 metric 或 value_raw 的辅助信息，但不能在无证据时随意把两个不同字段合并。
4. 未映射字段全部保留原字段名并进入 unmapped_fields，不删除。
5. 拆分字段，如 12.5 (mM)，只拆分字符串，原字符串保留；拆分规则必须有正则或位置依据并记录。

### 阶段 C：单位与格式标准化
1. 先记录原值、原单位、目标单位。
2. 只在以下条件同时满足时执行换算：原单位可识别、目标单位明确、换算系数已知、换算不跨科学含义，例如不能把质量浓度与摩尔浓度直接混换。
3. 换算输出包含：value_raw、normalized_value、unit_raw、unit_target、factor、formula、precision、rule_id、evidence。
4. 复合单位、数量级前缀、区间值：
   - 复合单位先拆成数值、前缀、基本单位，再按 SI 前缀表换算。
   - 区间值保留 value_low、value_high、value_center，不把区间当单点均值，除非材料明确给出均值。
5. 单位无法识别、脚注与数值不一致、存在单位待确认时，不换算；写入 gap_table，gap_type 为 unknown_unit、unit_conflict 或 ambiguous_expression。

### 阶段 D：重复检测与合并
1. 生成合并键，至少包含：substance_key、metric_key、condition_key、source_context_key。条件或来源上下文不同不得合并。
2. 物质名和指标先做同义词归一，使用可解释同义词表；例如 5-fluorouracil 与 5-FU 应是同义词，但仅在材料支持或公共化学名一致时才归一；没有依据时保留不同名并加入 synonym_review。
3. 两条记录合并条件：键完全一致且 source_context_key 一致。若只是数值相同但条件不同，标记 keep_separate。
4. 输出 duplicate_log：group_id、row_ids、decision，decision 可为 auto_merge、review、keep_separate；并记录 reason 和 evidence。
5. 自动合并只输出建议，不直接把不同来源的记录从原始表删除；在 data 中保留 merged_from 或 duplicate_of。

### 阶段 E：异常报告、证据索引与交付
1. 生成 gap_table，至少包含：gap_id、row_id、field、gap_type、description、evidence、action。
   gap_type 包括：missing_value、missing_header、missing_unit、unknown_unit、ambiguous_expression、footnote_conflict、encoding_error、out_of_range、duplicate_ambiguous。
2. 生成 evidence_index：按 row_id 列出关键输出的 locator 与 rule_id。
3. 运行状态：
   - success：全流程完成，输出行与输入行一致或明确合并；
   - partial：部分行或文件可解析，其余进 gap_table；
   - empty：没有可解析数据；
   - unsupported：文件类型无法处理。
4. 写入 /app/output/result.json，保留原 output_contract 字段，追加本 Skill 的字段；如环境允许，同时生成 /app/output/cleaned_table.csv。

## 5. 失败处理与边界
- 文件打不开：不要编造；status 为 partial，gap_type 为 file_unreadable。
- 表头或脚注缺失：记录为 missing_header 或 missing_footnote_unit，继续处理可处理列。
- 科学冲突：例如同一物质出现两个不同单位而无法判断时，gap_type 为 unit_conflict；不要为了统一而硬转。
- 去重冲突：来源上下文不同，不要合并；若同一条记录无法判断是否同一实验，decision 为 review。
- 超大规模：分批处理，保持 row_id 稳定；每批完成后写一次 partial 结果。

## 6. 交付前自查
1. 每个被改动的值都有 rule_id 和 locator。
2. 每个单位换算都有原值、原单位、目标单位、系数、公式。
3. 每个缺失、未知或冲突都在 gap_table。
4. 每组合并建议都有合并键和证据；没有合并键的不自动合并。
5. data 中原始列不被删除或覆盖。
6. result.json 包含 case_id、status、sources、uncertainty、change_records 等平台要求字段。

## 7. 最小示例
输入片段，仅示意，非正式案例：
```
source_file: table_1.csv
row_id: R001
raw: 12.5 mM
```
输出片段，仅示意：
```
row_id: R001
value_raw: 12.5 mM
normalized_value: 12.5
unit_raw: mM
unit_target: mM
rule_id: UC-01
locator:
  source_file: table_1.csv
  row_id: R001
  column_raw: concentration
  quote: 12.5 mM
gap_table: []
```
若单位未知，则 normalized_value 为空，gap_table 新增 unknown_unit，不猜测。

## 8. 维护方式
- 新增字段：更新字段映射清单，不改已稳定行身份。
- 新增单位：在单位规则表中增加单位名、目标单位、系数、证据，保留旧规则。
- 新增同义词：在同义词表中增加词条，标注依据；不确定的同义词进入 review。
- 规则优先级：字段映射先于单位解析，单位解析先于合并键判定，合并键判定先于异常上报；冲突时保留原始值并报 gap_table。