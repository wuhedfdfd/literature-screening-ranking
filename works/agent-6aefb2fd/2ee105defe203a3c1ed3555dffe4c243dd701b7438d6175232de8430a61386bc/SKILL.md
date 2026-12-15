---
name: reproducible-multistep-analysis
description: 面向固定科研数据表的多步骤分析 Skill，按“字段核对→清洗→统计前提→分析→图→报告回填”串成一条链，所有数字带来源定位、分母与可复算表达式，输出统一 result.json 与证据账本；适用于表格型固定案例的清洗/比较/出图/报告，不适用于非结构化文本挖掘或需要外部数据库凭据的场景。
---

# 可复算多步骤科研数据分析

## 1. 用途与适用边界

本 Skill 把一批原始表格推进到可交回组会的说明：导入、字段核对、清洗、描述/推断统计、选图出图、报告数字回填，每一步都落成可复核证据。

适用：
- 输入是结构化表格（CSV/TSV/Excel 导出）或本地 SQLite，有可用字段名或数据字典。
- 任务包含缺失/重复/异常处理、分组比较、图表选择、报告撰写中的至少一项。
- 单机可离线运行，Python 3 + 标准库为主，pandas/matplotlib 可选。

不适用（应明确回报而不是硬做）：
- 输入是扫描件/PDF 且无可解析表格层，或只有截图。
- 需要远程数据库凭据、网络 API、GPU 或大模型外部调用。
- 任务要求主观临床/生物结论，本 Skill 只做统计描述，不代替专家判断。

## 2. 输入

运行环境约定（以平台为准，缺失时自查）：
- 原始输入：`/input/case.json` 与 `task.md`。`case.json` 至少含 `case_id`，通常还含数据文件路径列表、字段字典、输出契约字段（任何 `output_contract` 允许的键都必须原样出现在结果中）。
- 工作目录：`/app/work`；交付目录：`/app/output`。
- 实际存在的材料以文件系统为准，**不要根据案例名称猜数据内容**。

开始前必须做的一件事：读取 `task.md` 与 `case.json`，摘出三样东西并写进 `analysis_plan.json`：
1. 数据文件清单与每个文件的字段名、dtype、行数、编码探测结果；
2. 任务明确要求的输出（图表、表格、结论、字段）；
3. `output_contract` 要求的全部键名。

## 3. 主流程（六步，顺序不可跳）

每步结束写一条 `evidence` 记录：`{"step", "inputs", "expr", "denominator", "result_ref", "timestamp"}`。所有中间产物写入 `/app/work`，最终产物写入 `/app/output`。

### 步骤 A：导入与字段对齐
- 逐文件读取，记录编码（utf-8→gb18030→latin-1 逐个尝试）、分隔符、首行是否表头。
- 输出 `field_map.json`：原字段名→规范字段名→dtype→单位→是否必需→缺失率。
- 检测：字段名大小写/空格/下划线差异；数值列混入非数值字符；单位前缀（如 mg vs g、%）；跨表主键是否对齐（求交集/差集并记录行数）。
- 任一必需字段缺失：不要静默改名填值，记 `status:"blocked"` 并在 `exceptions` 写明缺哪个字段、已完成到哪一步。

### 步骤 B：清洗与重复处理（规则先声明，后执行）
固定优先级，按此顺序并逐条计数：
1. 完全重复行：保留首个，记录删除条数。
2. 主键重复但值冲突：保留规则写入 `rules`（缺省按“非空字段最多”再按“时间最新”排序），记录每条冲突的键。
3. 类型修复：可解析则转数值，不可解析置缺失并记录原值。
4. 缺失：按任务要求；无要求时对数值列用中位数、分类列用众数，并同时保留“删除分支”的行数供回退对比。
5. 异常值：必须写明判定式，缺省用 IQR（Q1-1.5IQR, Q3+1.5IQR）或 |z|>3，二选一并写清；异常值默认**标记不删除**，另给删除分支的统计对比。

每步输出一行 `cleaning_ledger.csv`：`step,rule,rows_before,rows_after,rows_changed,note`。**统计分母**统一写作 `N_after_cleaning`，报告中每个比例必须给出分母数值。

### 步骤 C：统计前提检查（先检查再选方法）
对每个分组比较：
- 各组 n；若任一组 n<3，标记 `insufficient_n`，只出描述统计，不做检验。
- 正态性：n<50 用 Shapiro-Wilk（若 scipy 可用），否则略过并说明；退化/零方差列记 `degenerate`，跳过检验。
- 方差齐性：Levene；不齐则用 Welch t 或 Wilcoxon。
- 多重比较：组数>2 时记录是否做校正（Benjamini-Hochberg 或 Bonferroni），写清族大小。
- 检验选择、前提结论与 p 值一起写入 `stats.json`，字段含 `test, groups, n_per_group, assumptions, statistic, p_value, correction`。若方法未执行，写 `performed:false` 与原因，**不要编造 p 值**。

### 步骤 D：描述统计与分组结果
- 输出 `summary.json`：每列 `n, n_missing, mean, sd, median, q1, q3, min, max`（数值）；分类型 `counts` 与分母。
- 零值、单值、全缺失列必须出现在结果中并标注，不得跳过。
- 每个数值都要能由 `expr` 指向的 `result_ref`（CSV/JSON 路径+行号）复算。

### 步骤 E：图表选型与出图
- 单变量分布→直方图或箱线图；两组比较→带散点的箱线图；多组→箱线图+点；两连续变量→散点；分类频数→条形图。
- 误差棒写法固定：均值±SE 或 中位数[IQR]，图注必须写明是哪一种与 n。
- 每张图另存 `figure_data/<fig>_data.csv`（即作图用的精确数据），保证图形与底层数据同源。
- 绘图库不可用时，退化为输出 `figure_spec.json`（图型、x/y 字段、过滤条件、分组），并在 `exceptions` 说明未渲染。

### 步骤 F：报告回填
- 报告只从 `summary.json`/`stats.json`/`cleaning_ledger.csv` 取数，禁止手写数字。
- 每个数字后括注来源键，例如 `均值 3.21（summary.json:height.mean）`。
- 正文结构：数据与清洗、前提检查、结果、图、限制与不确定性。

## 4. 输出契约

最终 `/app/output/result.json` 至少包含：

```json
{
  "case_id": "<取自 case.json>",
  "status": "completed | partial | blocked",
  "sources": [{"path": "...", "rows": 0, "sha_or_mtime": "..."}],
  "cleaning": {"rules": [], "rows_in": 0, "rows_out": 0, "ledger": "cleaning_ledger.csv"},
  "stats": {"summary_ref": "summary.json", "tests_ref": "stats.json", "denominator_note": "N_after_cleaning"},
  "figures": [{"name": "...", "data_ref": "figure_data/...", "error_bar": "SE|IQR|none"}],
  "report": {"path": "report.md", "numbers_source": "summary.json/stats.json"},
  "evidence": [],
  "exceptions": [],
  "uncertainty": [],
  "change_log": [{"time": "...", "change": "..."}]
}
```

`output_contract` 要求的其余键必须补齐，缺失键名要写 `null` 并在 `exceptions` 说明原因，而不是删键。

## 5. 异常分支处置（必须显式记录）

| 情形 | 处置 | 记录字段 |
|---|---|---|
| 空表或 0 行 | 停止后续统计，status=blocked，保留表头与探测信息 | exceptions |
| 必需列缺失 | 停止依赖该列的步骤，其余照做，status=partial | exceptions.missing_columns |
| 类型不符 | 可转则转，否则置缺失并保留原值样本 | exceptions.type_errors |
| 除零/全相等 | 均值 sd 处置 0 或 null，检验跳过 | exceptions.degenerate |
| 编码错误 | 依次换编码，仍失败按二进制读取并报错 | exceptions.encoding |
| SQLite 连接失败/表不存在 | 列出库中可见表名，status=partial | exceptions.sql |
| 权限不足 | 记录路径与 errno，不静默跳过 | exceptions.permission |
| 绘图库缺失 | 退化为 figure_spec.json | exceptions.plot |
| 歧义（单位不明/口径不清） | 保留两套口径结果并标注不确定 | uncertainty |

任何异常都不得通过“删掉该行/该列”而不计数的方式隐藏。

## 6. 最小调用示例（示意，非正式案例结果）

输入示意：
```json
{"case_id":"demo-01","files":[{"path":"data/demo.csv"}],"output_contract":{"required":["case_id","status","summary"]}}
```

Agent 执行：
1. 读 task.md 与 case.json，写 analysis_plan.json；
2. 按步骤 A–F 顺序调用本 Skill 描述的文字流程与核心脚本；
3. 将产物写入 /app/output，检查 result.json 可被 json.load 解析。

示意输出（虚构示例，不是任何正式案例结果）：
```json
{"case_id":"demo-01","status":"completed","cleaning":{"rules":["dedup_first"],"rows_in":10,"rows_out":9},"summary":{"height":{"n":9,"mean":1.7}},"exceptions":[]}
```

## 7. 交付验收清单

- [ ] result.json 合法 JSON，含 case_id 与 output_contract 全部键；
- [ ] 每个报告数字能在 summary.json/stats.json 中找到同值来源键；
- [ ] cleaning_ledger.csv 的行数与 rows_in/rows_out 对得上；
- [ ] 每张图有 figure_data CSV 且行数与过滤后的分母一致；
- [ ] 未执行的检验写 performed:false 且有原因；
- [ ] exceptions 覆盖所有检测到的异常，未静默跳过；
- [ ] change_log 至少一条，记录本次运行的关键选择。

## 8. 资源与版本

- Python ≥ 3.9；pandas、matplotlib、scipy 若可用则用，不可用按退化分支处理。
- 本 Skill 不依赖网络与外部凭据；不携带预制案例答案。
- 维护：所有规则改动需同步更新 rules 与 change_log 字段。
