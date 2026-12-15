---
name: research-kb-organizer
description: 科研资料库整理与带引用问答 Skill。用于盘点多目录多格式科研文件，建立含哈希、来源、权限、版本的清单，处理重复副本、同名冲突、历史版本与缺失元数据，保留原始资料不动，并在检索问答时给出可回链到文件/版本/段落的引用与分级不确定性提示。适用于科研知识库问答的整理与证据核对，不适用于无源数据补造或权限绕过。
---

# 科研资料库整理与带引用问答

## 1. 用途与适用条件

本 Skill 把一个科研资料目录整理成可检索、可交接、可复核的知识库，并在其上完成带来源引用的问答。它面向三类输入：跨目录多格式（PDF、Markdown、TXT、DOCX 文本导出、CSV 等）文件集合；含重复副本与历史版本的资料；元数据不完整或存在同名冲突的资料。

适用：给定实际文件目录或案例 JSON 描述的文件库，需要产出文件清单、元数据、版本关系、检索问答和复核证据。
不适用：无原文依据的事实补造；权限受限文件的越权读取；对扫描件无文本层时凭空生成内容；用预制答案替代实际运行。

## 2. 输入约定

执行时优先读取 `/input/case.json`、`task.md` 和 `/input` 下的材料。case.json 可能包含：case_id、任务说明、文件根目录、问题列表、约束（如评分证据范围）、既有元数据。

本 Skill 定义统一的输入抽象（若 case.json 字段不同，按下表映射）：

| 抽象字段 | 含义 | 缺失时处理 |
|-|-|-|
| case_id | 案例标识 | 用目录名+时间戳 |
| root | 资料根目录 | 取 /input |
| questions | 需回答的问题 | 只做整理不问答，并在结果标注 |
| policies | 命名/去重/版本规则 | 采用本文默认规则 |
| admin_notes | 管理性版本说明 | 视为弱证据，单独标注 |

输出统一写入 `/app/output/result.json`（外加可选清单文件 `inventory.csv`、`answers.md`、`changelog.md`）。

## 3. 主流程

### 3.1 盘点与快照（不修改原始资料）

1. 递归遍历 root，记录相对路径、大小、修改时间、可读性。
2. 对每个可读文件计算 SHA-256 哈希。不可读文件（权限或损坏）记录为 `status=unreadable`，不计算伪造哈希。
3. 判断格式：按扩展名与实际探测（如 PDF 头 `%PDF-`）。对 PDF，若无可提取文本层，标记 `text_extractable=false`，不臆造文本。
4. 原始资料只读：任何重命名、移动、去重均只作用于“整理副本”或仅产生索引映射，绝不删除或覆盖原始文件。如需物化整理，复制到 `/app/work/organized/`，不改原处。

### 3.2 元数据抽取

每文件至少产出字段：path、sha256、size、mtime、format、source（相对根路径或管理备注来源）、permission（可读/不可读/受限）、version（若可从文件名或管理备注推断）、title（若可提取）、extract_status。

提取规则：
- 标题：优先文档内首个一级标题/PDF 元数据 Title；缺失则用文件名去扩展名，标记 `derived=true`。
- 版本：从文件名匹配 `v\d+`、`_final`、`_rev`、日期戳；从 admin_notes 读取已声明的版本；两者冲突时以 admin_notes 为“声明版本”，文件名版本记为 `name_version`，并标记 `version_conflict=true`。
- 缺失字段一律显式写 `null` 并记入 `missing_fields`，不填占位假值。

### 3.3 重复与版本关系

**幂等原则**：以 `sha256` 作为内容主键。相同哈希 = 同一内容。重复导入时，已存在哈希直接复用既有条目（`dedup=duplicate`），不新增记录；对同一文件重复运行，清单条目数不变，仅 `run_count` 增加。

- 完全重复：内容哈希相同 → 归为同一 `content_id`，任一路径标记 `is_primary=true`（选最浅路径、最早 mtime、命名最规范者），其余为 `is_copy=true` 并记录 `duplicate_of`。
- 同名不同内容：同一文件名（同目录或跨目录）但哈希不同 → 标记 `name_conflict=true`，各自保留独立 `content_id`，不论断谁对，交人工确认，记录冲突对。
- 版本链：对同名冲突且可排序者（版本号/日期），形成 `versions=[content_id_old, content_id_new]`，标注为“推断版本链”，并标 `inferred=true`。管理备注声明的版本优先于推断。

### 3.4 目录与知识结构

按资料主题/类型建逻辑分类（论文、数据、笔记、管理记录），写 `catalog`：每个 `content_id` 的类别、主路径、别名路径、版本位次。仅记录映射，不移动原件；物化整理副本时路径写入 `organized_path`。

### 3.5 检索问答与证据回链

对每个问题：
1. 检索范围声明：限定在 `permission=readable` 且 `text_extractable=true` 的 content_id 上。
2. 召回：按关键词/标题/元数据过滤，返回候选及命中片段。
3. 分块引用：每个引用给出 `content_id`、`path`、`sha256`、`version`、`locator`（页码或段落号/字符区间）、`quote`（原文精确片段）。禁止用未在原文出现的句子充当引用。
4. 论断-证据对齐：回答中每条关键论断后挂引用 id；无引用支撑的论断必须移入“未证实”区。
5. 不确定性分级：
   - `supported`：有直接原文片段支撑。
   - `conflicting`：不同版本/文件片段互相矛盾 → 列出双方证据，不断言。
   - `insufficient`：检索范围内无相关证据 → 明确写“知识库中无依据”，并说明缺什么（缺哪类文件/缺哪版本）。
   - `unreadable`：相关文件不可读或无文本层。
   - `permission`：相关文件权限受限。
6. 缺证判断是硬要求：不能把“没找到”写成“没有”，应写“在已整理并可读范围内未找到，缺 X”。

### 3.6 记录与日志

写 `changelog.md`：每次运行的输入快照（根路径、文件数、清单哈希）、跳过项及原因、冲突项、幂等复用项、恢复动作、写入的输出文件。日志不得包含凭证。

## 4. 输出契约（result.json）

必须含：

```json
{
  "case_id": "...",
  "status": "success|partial|failed",
  "files": [{"path":"...","sha256":"...","size":0,"mtime":"...","format":"...","permission":"readable","version":null,"name_version":null,"source":"...","missing_fields":[],"extract_status":"ok|no_text|unreadable","dedup":"unique|duplicate","is_primary":true,"duplicate_of":null,"name_conflict":false}],
  "catalog": [{"content_id":"...","category":"...","primary_path":"...","aliases":[],"version_rank":0}],
  "conflicts": [{"type":"name_conflict|version_conflict","items":["..."],"note":"..."}],
  "skipped": [{"path":"...","reason":"..."}],
  "answers": [{"question":"...","claims":[{"text":"...","citations":["c1"],"confidence":"supported|conflicting|insufficient|unreadable|permission"}],"citations":{"c1":{"content_id":"...","path":"...","sha256":"...","version":null,"locator":"p.3","quote":"原文片段"}},"missing":"缺什么"}],
  "uncertainty": {"unreadable":0,"permission":0,"conflicting":0,"insufficient":0},
  "runs": [{"run_id":"...","input_snapshot_hash":"...","outputs":["..."]}],
  "notes": "..."
}
```

`status` 只有在全部问题均产出（含显式 insufficient）且清单完整时为 `success`；有跳过或冲突未决时为 `partial`；无有效输出为 `failed`。

## 5. 异常与恢复

| 情况 | 处置 |
|-|-|
| 文件不可读/损坏 | 记 `unreadable` + 哈希置 null，跳过内容抽取，列 skipped |
| 扫描件无文本层 | `extract_status=no_text`，问答中记 `unreadable`，提示需 OCR 或人工 |
| 权限受限 | `permission=restricted`，不读取内容，问答记 `permission` |
| 目录为空 | status=partial，notes 说明，不造假清单 |
| 重复导入 | 哈希命中复用，不新增，计数 run_count |
| 同名冲突 | 保留双方，标 `name_conflict`，交人工，不删除 |
| 版本冲突 | admin_notes 优先，标 `version_conflict` |
| 证据互相矛盾 | 记 `conflicting`，并列双方引用，不下结论 |
| 中途失败 | 先写 partial result.json，记录已完成项，便于续跑 |

## 6. 自查清单

- 每个原始文件是否都有对应条目，哈希或 unreadable 标注无误？
- 重复项是否用哈希判定，重复运行条目数是否稳定？
- 同名冲突是否保留双方、标记冲突、未擅自删除？
- 缺失元数据是否显式 null 并记入 missing_fields？
- 每条关键论断是否都有 quote 原文片段与 locator？
- 无依据问题是否写“缺什么”而非编造？
- 原始资料是否未被修改或删除（比对哈希与 mtime）？
- changelog 是否足以让他人复跑？

## 7. 最小调用示例（示例，非正式结果）

输入：`{case_id:"demo", root:"/input/demo", questions:["论文中报告的样本量是多少？"]}`。
输出片段：
```json
{"case_id":"demo","status":"success","answers":[{"question":"论文中报告的样本量是多少？","claims":[{"text":"样本量为 120","citations":["c1"],"confidence":"supported"}],"citations":{"c1":{"content_id":"abc","path":"paper_v2.pdf","sha256":"...","version":2,"locator":"p.4","quote":"A total of 120 participants..."}},"missing":""}]}
```

## 8. 依赖与资源

纯文本处理，无强制外部依赖；PDF 文本提取可用预装工具，若环境缺失则标记 no_text 或说明未安装，不伪造抽取。不依赖个人文件、Zotero 账户或出版方修订。
