---
name: stats-analysis-reproducible
version: 1.0.1
description: 科研统计分析与结果解读 Skill。对固定案例数据完成字段语义核对、重复/缺失/异常审计、描述统计、假设检验、效应量与置信区间，并输出可逐项复算的结构化结果、清洗规则表、异常分支与运行环境记录。当任务涉及两组/多组比较、效应量、置信区间、缺失值或重复记录处理、SQLite/CSV/表格数据读取时调用。
metadata:
  category: research-statistics
  inputs: [/input/case.json, task.md, /input/*]
  outputs: /app/output/result.json, /app/output/clean.csv, /app/output/evidence/*
  language: python3 (numpy, scipy, pandas, statsmodels 可选)
---

# 科研统计分析与结果解读 Skill

## 1. 用途与适用边界

本 Skill 把一个带缺陷的科研数据表处理成可统计状态，并产出可复核的描述统计、推断统计、效应量、置信区间与结果解释。

适用：小样本到中等样本（n<10000）的组间比较（1–3 组）、配对/非配对设计、连续或有序数据、常见分类关联；数据存在缺失、重复、异常或单位/字段歧义；数据源为 CSV、TSV、表格文本或 SQLite 数据库。

不适用，须明确拒绝或标注 partial：
- 生存分析、混合效应/重复测量时序、复杂抽样权重、多重插补建模；
- 样本量估算、实验方案设计、论文写作；
- 需要未提供的外部金标准或数据库凭据的任务。

遇到不适用情形，输出 `status: partial` 或 `status: unsupported`，说明已做与未做的部分，不伪造结果。

## 2. 输入约定

运行时提供 `/input/case.json` 与 `task.md`，以及案例材料文件（CSV/TSV/SQLite/表格文本等）。

先读 `task.md` 与 `case.json`：
- `case_id`、任务要求、`output_contract` 字段列表；
- 数据字典：列名、语义、单位、允许值、缺失编码（如 `NA`、空串、`-999`、`?`）；
- 分组变量、因变量、配对键、时间/批次字段；
- 数据来源声明：可能是 `data_file`、`data_path`、`database_file`、`table_name`、`query`、`inline_data` 或未声明。

### 2.1 文件解析顺序（必须执行）

禁止只等待 `data_file` 或 `data_path` 字段。先列举 `/input` 下实际存在的文件，再与 `case.json` 中的来源字段交叉匹配：

1. 读取 `task.md`，提取任务要求、字段语义和输出契约。
2. 读取 `/input/case.json`。
3. 列举 `/input` 目录下的实际文件（含扩展名、大小、sha256）。
4. 若 `case.json` 指定了来源路径，校验该路径在 `/input` 下存在且可读；若不存在，不得假装存在，记录为 `source_missing` 并继续寻找其他可用来源。
5. 若存在 SQLite 文件（`.db`、`.sqlite`、`.sqlite3`），使用只读连接打开：
   - 先列 `sqlite_master` 中的表与视图；
   - 按 `table_name` 或 `query` 读取，两者都缺失时拒绝猜测业务表，记录 `ambiguous_table` 并进入 `manual_review`；
   - 记录 `database_file`、`table_name`、`query`、`n_rows_read`；
   - 使用 `sqlite3` URI mode=ro，并对每个表执行 `SELECT COUNT(*)` 与首 20 行预览。
6. 若存在 CSV/TSV，优先按 `data_file`/`data_path` 读取；没有指定时，若只有一个候选数据文件且任务描述能匹配其列语义，可使用该文件，但必须在 `source_decision` 写明选择依据。
7. 若只有 `inline_data`，直接读取并保留来源标记。
8. 若没有任何可用数据源，`status: partial`，在 `result.json` 的 `interpretation.manual_review` 与 `limitations` 写明。

任何情况下，最终读取的数据源必须写入 `result.json.inputs.files`：路径、sha256、行数、列名；SQLite 还须写表名与查询语句。不允许使用题面标签或文件名推断未实际存在的数据。

## 3. 主流程（必须按序执行，每步留证）

### 步骤 A：原始快照
- 记录文件路径、大小、哈希（sha256）、读取行数、列名与 dtype。
- SQLite 额外记录表名、查询语句与读取行数。
- 保存原始数据前 N=20 行到 `evidence/raw_head.txt`，记录 `n_raw`。

### 步骤 B：字段语义与单位核对
- 逐列写 `field_map`：列名→语义→单位→类型→缺失编码→是否可用于分析。
- 单位冲突（如 μg vs mg、字符串数值、日期越界）列入 `ambiguities`，并给出决策与理由。
- 数值列若有单位换算，写入 `transformations`（原值→换算因子→新值），保留原列。

### 步骤 C：重复记录审计
- 判定键：优先使用材料声明的唯一键；否则用全部业务列（排除自动 ID/时间戳）判全等重复。
- 记录 `n_dup_rows`、`dup_groups`（组内条数）、去重策略（保留首条/需人工确认）、去重后 `n_dedup`。
- 若重复行字段值冲突（同键不同值），不得静默合并，标记 `conflict_dup` 并进入 `manual_review`。

### 步骤 D：缺失审计与分母口径锁定
- 按列与按组统计缺失数、缺失率；记录 `n_missing_per_col`、`missing_rate`、`n_complete_case`。
- 缺失率 >30% 的列：标记 `high_missing`，默认不进入主推断；若任务要求，改用明确列示的成对删除并在 `limitations` 说明。
- 缺失机制无法验证时，不得声称 MCAR/MAR；只用完整案例分析并报告删除条数。
- **口径锁定表（必须写入 `audit.denominator_trace`）**：对每个进入推断的分析，写出：
  - `n_raw`：原始读取行数；
  - `n_dedup`：去重后行数；
  - `n_removed_duplicates`：等于 `n_raw - n_dedup`；
  - `n_missing_in_analysis_vars`：在分组变量与因变量中至少有一个缺失的行数；
  - `n_invalid_in_analysis_vars`：在分组变量或因变量中属于无效值的行数；
  - `n_analysis`：最终进入推断的行数；
  - 校验式：`n_dedup - n_missing_in_analysis_vars - n_invalid_in_analysis_vars == n_analysis`。
- 若分母口径不一致，不得继续报告推断统计，先修正口径并记录修正前后差异。

### 步骤 E：异常值审计
- 连续变量用 IQR 规则（<Q1-1.5IQR 或 >Q3+1.5IQR）标记，另报 z 分数 >3 的数量；两者口径分开写。
- 异常值不静默删除：默认保留并在敏感性分析中给出“去掉 IQR 异常后”的结果对照；若任务要求剔除，写清规则与条数。
- 物理不可能值（负身高、单位越界）单列 `invalid_values`，从主分析剔除并留证，剔除条数并入步骤 D 的 `n_invalid_in_analysis_vars`。

### 步骤 F：描述统计
- 对数值变量：n、均值、SD、中位数、Q1、Q3、IQR、min、max、偏度、峰度；注明单位和口径（含/不含缺失与异常）。
- 对分类变量：频数、占比（分母写明 `n_denominator`）。
- 分位数使用线性插值（与 numpy 默认一致），在 `methods` 写明。
- 描述统计中的 n 与步骤 D 口径表对应：默认报告去重后非缺失 n；若同时给完整案例 n 与主要分析 n，必须分别命名。

### 步骤 G：统计假设检验与检验选择
按以下决策表选择（写入 `decision_trace`）：
1. 组数=1：单样本/配对差异用单样本 t（n≥30 或正态）或 Wilcoxon。
2. 组数=2 非配对：Shapiro-Wilk（每组 n≥3）判正态；Levene 判方差齐。正态且齐→Welch t（默认不假设齐性，更稳健）；正态但方差不齐→Welch t；非正态且小样本→Mann-Whitney U。
3. 组数=2 配对：差值 Shapiro-Wilk 正态→配对 t；否则 Wilcoxon 符号秩。
4. 组数≥3 非配对：正态且齐→单因素 ANOVA；否则 Kruskal-Wallis。
5. 分类×分类：期望频数均≥5→卡方；否则 Fisher 精确（2×2）。
6. 组内方差为零或 n<3：拒绝检验，写 `status: partial` 并说明原因。
7. 多重比较：组数≥3 或检验数>1 时，用 Holm 校正；记录原 p 与校正后 p。

正态性/方差齐检验结果本身不作为“数据一定正态”的证明，只作为方法选择依据，并写入 `assumption_checks`。

### 步骤 H：效应量与置信区间
- 两组独立、正态：Cohen's d（用合并 SD），并给 95% CI（非中心 t 或 bootstrap，写清方法）。
- 两组非正态：Hedges' g 或秩二列相关 r = 2U_B/(n_A×n_B) − 1（U_B 以 B 胜 A 计，平局计半），附 bootstrap 95% CI（种子见步骤 J）。
- 配对：Cohen's dz。
- 多组 ANOVA：η² 或 ω²；Kruskal-Wallis：ε²。
- 分类：Cramér's V。
- 连续估计（均值差、中位数差）必须给 95% CI；区间含义写成“重复抽样下该参数区间覆盖真值的频率”，不得写成个体取值范围。
- 效应量方向：写清“组B减组A”或相反，并与均值差方向一致。

### 步骤 I：结果解释
- 分开写：统计显著性（p）、效应量大小、区间是否跨 0、实际意义（结合单位）。
- 不把 p<0.05 写成“证明有效”；写“在该样本与检验假设下，观察到差异，证据强度与不确定性如下”。
- 列 `limitations`：样本量、缺失比例、异常值影响、假设是否满足、多重比较是否校正、剩余不确定。
- 列 `manual_review`：字段单位歧义、重复冲突、无效值、SQLite 表选择不明、需领域知识判断之处。

### 步骤 J：复现证据与随机种子
- 记录 Python/包版本（`sys.version`、numpy/scipy/pandas/statsmodels 版本）。
- 若用 bootstrap，固定 `seed=20240501`，记录 `n_boot=2000` 与采样方法。
- 每个统计量写 `formula`（如 `t = (mean_B - mean_A) / sqrt(s_B^2/n_B + s_A^2/n_A)`）和中间值，使他人可复算。
- 保存 `evidence/step_log.jsonl`，每步追加 `{step, input_n, output_n, params, result_digest}`。
- 保存清洗后数据 `clean.csv` 与规则表 `rules.json`。

## 4. 输出契约

必须写 `/app/output/result.json`，至少包含：

```json
{
  "case_id": "...",
  "status": "ok|partial|unsupported",
  "skill_version": "1.0.1",
  "inputs": {"files": [{"path":"...","sha256":"...","n_raw":0,"source_type":"csv|sqlite|inline","table":null,"query":null}], "field_map": [], "ambiguities": [], "source_decision": []},
  "audit": {"duplicates": {}, "missing": {}, "outliers": {}, "invalid_values": [], "denominator_trace": {}},
  "descriptive": {},
  "assumption_checks": {},
  "inference": {"method": "", "statistic": null, "df": null, "p_value": null, "p_adjusted": null, "decision_trace": []},
  "effect_size": {"measure": "", "value": null, "ci95": [null, null], "direction": "", "method": ""},
  "interpretation": {"statistical": "", "practical": "", "limitations": [], "manual_review": []},
  "evidence": {"clean_csv": "clean.csv", "rules_json": "rules.json", "step_log": "evidence/step_log.jsonl", "runtime": {}},
  "change_log": ["1.0.1: input source enumeration + denominator trace"]
}
```

`output_contract` 里出现的其他字段必须一并补齐，缺项写 `null` 并在 `limitations` 说明。

## 5. 最小调用示例（示意，非正式案例结果）

输入（示例数据 `demo.csv`）：

```
id,group,value
1,A,10.2
2,A,9.8
3,A,
4,B,12.1
5,B,12.0
6,B,12.4
6,B,12.4
```

本例含重复行，先对照主键与所有业务字段确认重复，再记录两行属于重复组、实际减少一行。A 组有效 n=2，只报告描述统计。若需从包根生成辅助草稿，见第 8 节。

示意输出（仅说明字段形态，不是正式结果）：

```json
{"case_id":"demo","status":"partial","audit":{"duplicates":{"n_dup_rows":2,"n_dedup":6},"missing":{"value":{"n_missing":1,"rate":0.1667}},"denominator_trace":{"n_raw":7,"n_dedup":6,"n_removed_duplicates":1,"n_missing_in_analysis_vars":1,"n_invalid_in_analysis_vars":0,"n_analysis":5}},"inference":{"method":"none","p_value":null},"interpretation":{"limitations":["A 组有效样本不足 3"],"manual_review":["单位未声明"]}}
```

示例中的 `null` 表示该字段需实际运行填写，禁止把示例数字当作正式答案。

## 6. 歧义与失败处理

| 情形 | 处置 |
|-|-|
| 字段单位未声明 | `ambiguities` 记录；若两种单位会改变结论，写 `manual_review`，不强行下结论 |
| 缺失编码不明 | 先枚举该列唯一值，识别 `?`/`NA`/`-999` 等，记录识别依据；无法确认时保留原值并标 `manual_review` |
| 重复行冲突 | 不合并；标 `conflict_dup`，主分析用去重后唯一值并在 `limitations` 说明 |
| 组内方差为零 | 拒绝 t/ANOVA；`status: partial`，说明无法估计效应量 |
| 某组 n<3 | 仅描述统计，按步骤 G 记录限制 |
| 缺失率>50% | 该列不进入推断；`status: partial` |
| 数据文件缺失 | 先列出 /input 实际文件；无法确认来源时 `status: partial`，不臆造数据 |
| SQLite 表名未声明 | 列 sqlite_master；仍无法确定业务表时 `manual_review`，不随机选表 |
| SQLite 连接失败 | 记录错误与查询，`status: partial`，不臆造数据 |
| 任务超时/中断 | 先写部分 `result.json`（`status: partial`），保留已完成证据 |

单步失败不得中断整体交付：捕获异常，写 `step_log` 的 `error`，继续可执行步骤。

## 7. 交付验收清单

- [ ] `result.json` 可解析，含 `case_id`、`status`、全部 `output_contract` 字段；
- [ ] 实际输入文件、sha256、表名/查询语句与 `n_raw` 均已记录；
- [ ] `audit.denominator_trace` 口径校验成立，或已注明校验失败原因；
- [ ] 每个统计量有 `formula` 和中间值；
- [ ] 原始 n、去重后 n、有效 n、缺失 n、剔除 n 五处口径一致，可相加核对；
- [ ] 效应量与置信区间方向一致，区间方法写明；
- [ ] 显著性结论未写成“证明”；
- [ ] 异常、缺失、重复、无效值均有明确处置规则和条数；
- [ ] 运行环境与随机种子记录完整；
- [ ] `clean.csv` 可复算报告中的描述统计，且列名与大清洗规则对应；
- [ ] 无法判断项进入 `manual_review`，未静默处理。

## 8. 依赖与版本

- Python ≥3.10；numpy、scipy、pandas 必需；statsmodels 可选（仅用于 OLS/配对辅助）。
- 辅助初稿命令为 `python3 scripts/stats_core.py --case /input/case.json --out /app/work/stats`，从包根调用。仅用于可授权读取的本地 CSV 或 inline_data，明确 group_col、value_col、key_cols。该脚本只读取 `data_file`/`data_path` 或 `inline_data`，不读取 SQLite；SQLite 必须按本文件 2.1 节手动或扩展脚本读取，并记录表名与查询语句。
- 脚本适用于独立组的探索性比较，不能代替 A–J。另行核对缺失编码、有效样本量、零方差、配对设计和检验前提。配对、分类、Holm 校正等需按步骤 G 另算并记录，未执行的部分不得引用为结果。原始数据片段仅留在工作区。
- 先核对分组顺序与效应量方向。按任务选择图表，连续量按组展示分布与样本数，配对量用同一受试者连线，分类比例标明分母。标出单位、缺失与异常点。检查非有限数，改为 null 并解释。按 `schemas/result_schema.json` 核对基础结构，再按实际契约补齐证据与解释，检查完成后才写正式输出。
- 所有资源为 UTF-8 文本，无外部网络依赖。

## 通用核查补充

### 步骤 D 补充：缺失审计与分母口径锁定

在读取每个疑似缺失编码的字段时，先枚举其唯一值及频数，识别 `NA`、空串、`.`、`?`、`-999`、`null`、`None` 等候选编码。将候选编码写入 `audit.missing.missing_codes`，并注明识别依据；若同一列存在多种语义不同的缺失表示，分别计数，不合并为“缺失”。对每个进入推断的分析，锁定分母口径时使用转化后的分析变量，而不是原始变量：先按缺失编码转为 `NaN`，再检查无效值。写入口径表前执行两条核查：

1. 对分组变量与因变量，列出原始值频数，确认可疑非数值项未被读成 0；
2. 对最终进入推断的行，检查 `n_analysis` 是否等于 `n_dedup - n_missing_in_analysis_vars - n_invalid_in_analysis_vars`，并写入口径表校验字段。

若同一因变量存在分组内标准差无法估计，先保留该组描述统计，不把所有组纳入同一参数检验。

### 步骤 E 补充：异常值审计

对连续变量按组分别计算 IQR 与 z 分数：组内样本 n≥4 才报告 IQR 异常，n≥2 才报告 z 分数异常；样本不足时记 `insufficient_n`，不得跨组合并后计算。所有异常值只标记，不自动删除。记录每个变量按组内的 `q1`、`q3`、`iqr`、`lower`、`upper`、`n_iqr`、`mean`、`sd`、`z>3` 数量。若同一记录在多个分析变量上被标记为异常，单列 `audit.outliers.multivariate_flags`，但不在未说明规则前剔除。敏感性分析若要去掉异常，需写出剔除阈值、应用范围和剔除前后各组 n 及主要统计量，且不得作为主分析口径。
