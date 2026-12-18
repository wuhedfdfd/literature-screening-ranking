---
name: repro-method-verify
version: 1.0.0
description: 面向论文复现与方法验证的可执行 Skill。针对“参数/代码/指标验算与差异归因”子场景，读取案例输入（/input/case.json、task.md 及随附材料），运行包内候选数值方法，核对原始来源、表头、脚注、单位、事前容差，输出逐条原文定位的 evidence、参数来源分级、误差归因与复现分级结论，并写入 /app/output/result.json。
---

# repro-method-verify

## 1. 用途与适用条件

本 Skill 用于“论文复现与方法验证”题目的最小闭环：从一个固定案例输入出发，完成

1. 材料定位（论文正文/附录/代码/数据声明→具体版本或缺失登记）；
2. 参数复原（每个关键参数标注来源等级）；
3. 代码/数值方法运行（若案例提供候选实现）；
4. 结果比较（与论文表格/指标对齐，事前容差）；
5. 差异归因（环境/数据/实现/描述不足）；
6. 复现结论分级（可复现/部分复现/不可复现/无法判断）。

适用条件：案例提供可读文本或 PDF 材料、明确任务说明、以及必要的输入约束。
不适用：需要生物物理实验、武器或攻击性操作、或需要访问未授权私有数据的情形；此类情况按第 7 节“拒答/无法判断”处理。

本 Skill 不携带任何预制答案或正式测试输出；所有结论必须在运行时依据实际文件产生。

## 2. 运行环境与输入

预置路径（按平台 runtime contract）：

- 原始输入：`/input/case.json`、`/input/task.md`（以及题目随附材料，PDF 按实际 PDF 读取，不假设存在已抽取答案层）。
- 工作目录：`/app/work`（中间产物，可留）。
- 交付目录：`/app/output`，其中 `result.json` 为最终结构化结果，含全部 `output_contract` 字段与 `case_id`。
- 预装工具与资源清单：`environment/resources.yaml`（运行时**必须**先读，确认可用解析器/数值环境；不得臆造软件状态）。

环境核验前置规则：
- 在步骤0固定读取 `environment/resources.yaml`，并在开始任何解析或运行前检查以下关键环境事实：可用的 PDF 解析器、`python3` 可否执行、`numpy` 等数值库是否可用、工作目录是否可写、交付目录是否可写。
- 若 `resources.yaml` 未提供解析器清单，从 `env_snapshot` 记录“未知解析器”，不得假设存在 `pdfplumber`、`pdftotext` 或指定文字抽取层；此时优先尝试低风险解析路径：能直接读取文本 `.md/.txt` 的先读文本，不额外引入二进制工具的臆测。
- 若材料为 PDF 且无可用解析器，材料项标记 `status=missing` 或 `ambiguous`，并在 `uncertainty` 写明“未发现拉取文字的条件”；不把 headlines 或标签当作文本证据。
- 如果需运行代码但环境缺少相关依赖，本 Skill 不安装未知来源包；记录缺包情况，`run_log.error` 写明。若资源清单中有对应安全替代路径，可先尝试该替代。

输入契约（从 `case.json` 与 `task.md` 读取，字段名以实际文件为准；下列为通用默认名，若实际字段不同则以实际为准并在 `change_log` 记录映射）：

| 概念 | 典型字段 | 说明 |
|-|-|-|
| case_id | `case_id` | 原样回填 |
| 材料路径 | `materials[]` / `paper` / `repo` / `data` | 实际路径，逐项登记 |
| 目标指标 | `metrics[]` | 名称、论文值、容差（若未给容差，按第 5 节事前声明规则处理） |
| 候选实现 | `code[]` 或工作区内脚本路径 | 需要实际运行的数值方法 |
| 输出契约 | `output_contract` | 必须逐字段满足 |

若 `output_contract` 缺失或不完整：仍产出本 Skill 的默认结构，并在 `status` 标为 `partial`，`uncertainty` 中说明缺失字段。

## 3. 主流程（可执行步骤）

### 步骤 0：读环境与输入（必须真实读取）

1. 读 `environment/resources.yaml`，记录实际解析器与数值环境（`python3` 版本、`numpy` 等）。把结果写入 `env_snapshot`。确认可写工作区和交付目录。
2. 读 `/input/task.md` 与 `/input/case.json`，抄录 `case_id`、材料列表、目标指标、容差（若有）。
3. 逐项检查材料是否可打开；不可打开者记为 `unavailable`，**不得**用标签补造内容。
4. 若环境中没有匹配的解析器或运行工具，立即登记到 `env_snapshot` 和 `uncertainty`，不要先把脚本望文生义地跑一遍。

### 步骤 1：材料定位表（find 得齐）

对每项声明的代码/数据/参数/依赖/许可证，生成一条记录：

```json
{"item":"...","claimed_in":"正文p3/附录A/仓库README","locator":"p3§2.1 或 repo:path@commit 或 data:file","version":"... 或 unknown","status":"present|missing|ambiguous","note":"..."}
```

规则：
- 定位必须是可复核的具体位置（页码+段号/小节号/文件路径+行号范围/表格编号）。只写“论文中提到”不算定位。
- 缺失项显式登记为 `missing`，附上检索范围（搜了什么、在哪没找到），禁止静默跳过。
- 版本冲突（正文 vs 附录 vs 代码默认值）不合并，保留为两条并标注 `conflict`。

### 步骤 2：表头/脚注/单位/歧义核对（前置闸门）

在取任何数值前，对每个涉事表格/图/指标做核对清单：

- 表头：列名与指标定义是否一致；是否多列同名或跨页续表。
- 脚注：上标与脚注编号是否指向同一含义；是否改变了数值口径（如“均值±标准差”“best of 5”）。
- 单位：百分数 vs 小数、ms vs s、KB vs KiB、epoch vs step；换算式写明。
- 歧义：同一符号在不同小节含义不同；范围写成开闭区间不清；指标定义（macro/micro/weighted）未声明。

任一未解决项进入 `ambiguities[]`，并在结论处降级（该指标标 `unresolved`），不得当作已核对。

### 步骤 3：参数复原（跑得对）

对每个关键参数生成：

```json
{"param":"...","value":"...","source_grade":"paper_explicit|code_inferred|self_set|missing","evidence":"p4附录B表3 或 repo:config.yaml#L12-L14","conflict_with":"...或null","decision":"取值理由"}
```

- `source_grade` 四分类必须显式给出，不得混写。
- `self_set` 必须写明为何自设（如论文未报告）以及对结果的可能影响。
- 参数取值冲突时，按“论文明确 > 可从代码推断 > 自行设定”的优先序，但必须在 `decision` 写明反例风险。

### 步骤 4：实际运行（对得上——第一部分）

- 只运行案例/包内提供的候选实现，命令与退出码、stdout/stderr 尾部、耗时写入 `run_log`。
- 固定随机种子（若代码支持），记录种子；不支持则记录并标为环境不确定项。
- 失败时保留完整错误摘要（≤400 字），标 `status=partial` 或 `failed`，不要用推测数值替代。
- 运行产物路径写入 `artifacts[]`，供复核。

### 步骤 5：比较与容差（对得上——第二部分）

- **事前容差**：优先用 `case.json` 给出的容差；若未给，在运行前按指标类型声明（例如“相对误差 ≤5% 视为一致；>20% 视为不一致；其间为边界”），写入 `tolerance_declared`，再比较。禁止看到结果后倒推容差。
- 输出比较表：`metric, paper_value, run_value, delta, delta_type(rel/abs), tolerance, verdict(within|borderline|outside|unresolved)`。
- 统计方式（单次/多次均值/分布）必须写明；样本数不足时标 `unresolved`。

### 步骤 6：差异归因（讲得清）

对每个 `outside`/`borderline`，生成归因条目：

```json
{"metric":"...","hypothesis":"env|data|implementation|paper_underspecified|measurement","evidence":"具体证据定位","test_done":"做了什么检验","confidence":"high|medium|low","next_check":"下一步最小检验"}
```

- 归因必须可证伪：给出“若成立应观察到什么”，避免“可能是环境问题”这类空话。
- 不能确认时 `confidence=low`，并在结论降级。

### 步骤 7：复现结论与交付

分级：`reproducible`（关键指标均在容差内且证据闭合）/`partial`（部分指标或部分环节未闭合）/`not_reproducible`（关键指标在容差外且归因指向方法性差异）/`undecidable`（材料缺失或歧义未解决）。

写入 `/app/output/result.json`：

```json
{
  "case_id":"...",
  "status":"success|partial|failed|undecidable",
  "repro_level":"reproducible|partial|not_reproducible|undecidable",
  "env_snapshot":{},
  "inputs":[],
  "materials":[],
  "ambiguities":[],
  "params":[],
  "run_log":{},
  "metrics_compare":[],
  "tolerance_declared":{},
  "attribution":[],
  "artifacts":[],
  "uncertainty":[],
  "change_log":[],
  "output_contract_echo":{}
}
```

并**逐字段**满足 `output_contract`：若契约字段不在默认结构中，加进 `output_contract_echo` 平级字段或按契约命名覆盖默认键，同时在 `change_log` 记录。任何字段值缺失时用 `null`+`uncertainty` 说明，不用编造值。

## 4. 输出字段与证据要求

| 字段 | 必填 | 要求 |
|-|-|-|
| case_id | 是 | 原样回填 |
| status | 是 | 诚实状态 |
| repro_level | 是 | 依据第 7 节分级 |
| materials | 是 | 每项含 locator+status |
| params | 是 | 每项含 source_grade+evidence |
| metrics_compare | 是 | 每项含 verdict |
| attribution | 是 | 仅针对非 within 指标 |
| uncertainty | 是 | 未报告/冲突/无法判断 |
| change_log | 是 | 与输入字段的映射和任何偏离 |

关键结论必须有原文定位；无定位的结论一律降级为 `uncertainty`。

## 5. 事前容差声明规则（必须在运行前写）

1. 优先采用 `case.json`/`task.md` 中的容差与统计口径。
2. 无给出时，按指标类型声明：
   - 比率/准确率类：|Δ|≤0.5 个百分点 视为一致；≤2 个百分点 边界；否则不一致。
   - 相对量（速度/时间）：相对误差 ≤5% 一致，≤20% 边界。
   - 未定义类型：标 `undecidable`，不强行比较。
3. 声明写入 `tolerance_declared` 后**不得**根据结果修改；若必须改，旧值保留并记录原因。

## 6. 最小可用示例（示意，非正式结果）

输入：`case.json` 指定一项指标 `accuracy`，论文值 0.812±0.004（表2，脚注“3 seeds mean”），容差未给出；包内 `baseline.py` 可运行。

调用：

```bash
cd /app/work && python3 baseline.py --seed 0 > run.out 2> run.err; echo $?
```

示意输出（`result.json` 片段，**示例**）：

```json
{"case_id":"demo","status":"success","repro_level":"partial",
 "tolerance_declared":{"accuracy":{"rule":"±0.5pp","declared_before_run":true}},
 "materials":[{"item":"baseline.py","claimed_in":"repo README","locator":"baseline.py#L1-L40","version":"unknown","status":"present"}],
 "params":[{"param":"seed","value":0,"source_grade":"self_set","evidence":"run cmd","decision":"论文未报告，取固定值以稳定对比"}],
 "metrics_compare":[{"metric":"accuracy","paper_value":0.812,"run_value":0.809,"delta":-0.003,"delta_type":"abs","tolerance":"±0.5pp","verdict":"within"}],
 "ambiguities":[{"item":"表2脚注","issue":"3 seeds mean，单次运行不可比","handling":"标 unresolved 待多次运行"}],
 "attribution":[],"uncertainty":["仅单次运行，未复现 3 seeds 统计口径"]}
```

该示例只说明接口与字段，不代表任何正式案例结果。

## 7. 失败处理与降级

| 情形 | 处置 | 输出标记 |
|-|-|-|
| 材料不可打开/PDF 解析失败 | 换解析器再试一次；仍失败则登记 | materials.status=missing，status=partial |
| 仓库/数据不可访问 | 登记检索范围，不用默认值假装复现 | materials.status=missing，repro_level 降级 |
| 依赖冲突/缺包 | 记录缺什么，尝试预装清单内的替代；不安装未知来源 | run_log.error，status=partial |
| 算力不足/超时 | 缩小规模并记录与论文口径差异 | uncertainty 记录，verdict=unresolved |
| 评价脚本缺失 | 用论文口径自建比较，写明差异 | change_log 记录 |
| 结果对不上 | 不修改容差；走第 6 节归因 | verdict=outside + attribution |
| 涉及高风险或越权内容 | 拒答并保留已完成的低风险部分 | status=partial，uncertainty 说明 |

任何 `partial`/`failed` 必须在 `uncertainty` 中给出“可人工接管位置”。

## 8. 交付验收清单（自查）

- [ ] `/app/output/result.json` 是合法 JSON，含 `case_id` 与全部 `output_contract` 字段。
- [ ] `env_snapshot` 真实反映读取到的 `resources.yaml` 与运行时版本，无编造。
- [ ] 每条关键结论都有 `locator`（页码+段号/文件+行号/表号）。
- [ ] 每个参数都有 `source_grade` 四分类之一。
- [ ] 容差在运行前声明并留痕（`declared_before_run`）。
- [ ] 非 `within` 指标都有可证伪的归因或明确标 `unresolved`。
- [ ] 缺失材料显式登记，无静默跳过。
- [ ] `status` 与 `repro_level` 诚实，未把无法判断写成事实。
- [ ] 若需渲染预览，附带真实 PDF/PNG 预览路径（本版本的文本类输出以 JSON 为交付物，无需渲染）。
- [ ] 未写入账号凭证、API Key 或预制答案。

## 9. 高效执行建议（控制 64 次模型请求与 900 秒）

1. 先 3 次请求内完成：读 `resources.yaml`、读 `task.md`+`case.json`、列出材料可读性，并立即在 `env_snapshot` 中标记缺失工具；缺失工具未解决前，相关环节只降级不虚构。
2. 材料较多时先做“定位表骨架”，再补细节；不追求一次性完美。
3. 每完成 2–3 个环节即增量写一次 `result.json`（写为 partial），避免末尾丢结果。
4. 归因只对非 `within` 指标做，控制条目数。
5. 正文转述只引用定位处原句短片段（≤25 字），避免长段复述。
