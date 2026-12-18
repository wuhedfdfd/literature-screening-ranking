---
name: research-archive-organizer
description: 把混杂的科研资料目录整理成可检索、可交接、可回滚的归档结构。适用于期刊论文、预印本、会议论文、学位论文、补充材料、数据集和扫描件的批量分类、规范命名、去重与版本区分；当输入是文献目录或文件清单、需要输出目录结构、元数据清单、操作日志与回滚记录时使用。不适用于单篇精读、翻译、写作润色或文献检索发现。
---

# 科研资料归档整理器

## 1. 用途与边界

本 Skill 在给定输入目录上完成一次可复核的批量整理，产出：规范的目录层级、规范化文件名、元数据清单、版本与重复关系、操作日志、回滚清单、未处理与冲突清单。核心原则：**原始资料只读保留，所有改动可回滚，缺失字段如实标注，不臆造元数据**。

不做：单篇文献精读、全文翻译、写作润色、文献检索发现、对 PDF 内容做语义结论。

## 2. 输入与前置检查

调用前确认：

- 输入目录（默认从 `/input/case.json` 的字段推断，其次 `/input`，或调用方显式给出）。
- 输出目录（默认 `/app/output`），必须与输入目录分离，绝不能把输出写进输入目录。
- 可写权限：无权读取或写入的路径要记录到失败清单，不中断整批。

启动时先做只读盘点，产出 `inventory.json`：每个文件的相对路径、大小、mtime、扩展名、只读权限位、SHA-256（对无法读取的文件记录 `hash_error`）。盘点阶段**不移动、不改名、不删除任何文件**。所有最终产物必须写到 `/app/output`；若 `/app/output` 或输入目录不可读/不可写，写入失败项并继续可完成部分，最后仍返回 `result.json`，不得因路径问题直接退出。

若输入目录为空或不存在：输出 `status=failed` 的 result.json，写明原因，不继续。

## 3. 整理主流程（五步）

### 步骤 A：识别与抽取元数据

对每个文件按扩展名分派：

- PDF：优先用可用的文本抽取工具读取首页/元数据；无文本层（扫描件）或加密时，标记 `metadata_status=needs_ocr` 或 `encrypted`，**不得用文件名以外的信息补全作者/年份/DOI**。
- 纯文本/JSON/MD 等：读取少量头部内容辅助识别。
- 其它（数据集、压缩包等）：仅按扩展名与文件名记录，标记 `type=dataset/other`。

元数据字段固定为：`title, authors, year, venue, doi, doc_type, language`。每个字段取值时同时记录来源 `provenance`：`file_content` / `pdf_info` / `filename` / `unknown`。任何字段无法确定时填 `null` 并把 provenance 记为 `unknown`，禁止推测填充。

`doc_type` 取值：`journal_article | preprint | conference_paper | thesis | supplementary | dataset | scan | other`。区分预印本与正式版时看 venue/DOI 是否存在可核实的正式出版信息；无法判断时标 `unknown` 并放入待人工确认清单。

### 步骤 B：去重与版本关系

1. **完全重复**：SHA-256 相同 → 同一组，保留一份为 `canonical`，其余标 `duplicate`，全部保留不删。
2. **疑似重复**：DOI 相同（非空）或（title+authors+year 归一化后相同）→ 同组，按 `doc_type` 判定：正式版优先于预印本；否则保留路径最浅/最早导入者，其余标 `variant` 并写明理由。
3. **同名不同源**：目标文件名相同但哈希不同 → 不覆盖，用 `标题__hash前8位` 后缀冲突消解，并在冲突清单记录双方来源。
4. 版本关系写入 `versions.json`：`{group_id, members:[{path, hash, role}], reason}`。

归一化规则（用于标题比较）：小写、去除标点与首尾空白、合并连续空格、全角转半角。

### 步骤 C：分类与目录层级

目录层级：`<doc_type>/<year或unknown>/<主主题>`。对非论文类材料，主主题可降级为受控主题或 `_unsorted`；doc_type 无法从可核验来源判定时，不得强制归入文献类型，先用 `other` 或 `scan` 并记录 uncertainty。主主题按以下优先顺序判定，且必须记录依据：

1. 显式关键词/主题字段（若输入提供）；
2. 标题与摘要中的领域词，命中受控词表 `taxonomy.md`（见配套资源说明）中的一级主题；
3. 均无法判定 → `_unsorted/`，并标注 `reason=no_signal`。

跨主题文件只进一个主目录，其余主题写入 `tags`（多标签），避免同一文件复制多份。标签粒度限制在一级/二级主题，同义词按词表合并，不新增未登记标签；新词只记录到 `pending_tags`，不混入正式标签。

### 步骤 D：规范命名

模板顺序：`作者姓-年份-标题短名`，缺失字段降级：

- 有作者有年份：`Smith-2021-ShortTitle.pdf`
- 缺作者：`Anon-2021-ShortTitle.pdf`
- 缺年份：`Smith-YYYY-ShortTitle.pdf`（保留 `YYYY` 以便后续补全，不使用猜测年份）
- 缺标题：退回原文件名主干 + 短哈希。
标题短名：取前 8 个词/60 字符，去除路径分隔符与特殊字符 `\ / : * ? " < > |`，中英文混排保留原字符，重复分隔符合并。

扩展名统一小写保留。改名只发生在输出目录，输入目录文件保持原名。

### 步骤 E：事务化落地与日志

整理动作分两类：

- **复制到输出目录**（默认策略）：保证输入侧零改动、天然幂等。目标已存在且哈希相同 → 跳过并记 `skipped_idempotent`；目标存在但哈希不同 → 冲突消解（步骤 B.3）。
- **原地移动/改名**（仅当调用方显式要求 `mode=move`）：写 `plan.json` 预演 → 执行 → 生成 `rollback.json`（每条含 `from,to,hash`），任何一条失败不阻止其余，失败项进入 `failures.json` 并保留原文件。

每次运行生成新的 `run-<timestamp>` 子目录存放日志，不覆盖历史日志。重复运行相同输入：清单与目标结构一致，新增日志标记 `skipped_idempotent` 的比例应接近全量。

## 4. 输出契约（result.json）

```json
{
  "case_id": "<从输入读取>",
  "status": "success|partial|failed",
  "inputs": {"root": "...", "file_count": 0, "inventory": "inventory.json"},
  "outputs": {
    "tree": "tree.json",
    "manifest": "manifest.json",
    "versions": "versions.json",
    "conflicts": "conflicts.json",
    "failures": "failures.json",
    "ops_log": "ops.jsonl",
    "rollback": "rollback.json"
  },
  "summary": {"organized": 0, "duplicates": 0, "variants": 0, "unsorted": 0, "skipped": 0, "failed": 0},
  "uncertainty": [{"path": "...", "field": "year", "reason": "no_source"}],
  "limits": ["..."]
}
```

`status=partial` 时必须列出 `limits`，说明哪些文件/字段未完成。所有计数必须与清单文件实际条目数一致。

## 5. 异常处理清单

| 情况 | 处置 |
|-|-|
| 加密 PDF | 标 `encrypted`，不抽取，进待确认清单 |
| 扫描件无文本层 | 标 `needs_ocr`，仅用文件名信息，不补元数据 |
| 损坏文件 | 记录 `hash_error`/`parse_error`，复制到 `_quarantine/`，不中断 |
| 中文乱码文件名 | 保留原始字节路径记录，规范化名用安全字符，冲突按步骤 B.3 |
| 同名不同版本 | 不覆盖，冲突消解 + 冲突清单 |
| 无权限 | 记入 `failures.json`，继续其余 |
| 输入为空 | `status=failed` |

## 6. 调用方式与最小示例

最小调用：

```
输入：/input/case.json + 案例目录
输出：/app/output/{result.json, inventory.json, manifest.json, versions.json, tree.json, ops.jsonl, rollback.json, failures.json, conflicts.json}
执行：按第 2-3 节步骤，先只读盘点，再复制到输出并生成日志
```

示意（**仅为示例，不是正式案例结果**）：输入一份 PDF `paper.pdf`，抽取到 title="A Study"，作者 Smith，年份 2021，doc_type=journal_article，主题命中"材料"，输出到 `journal_article/2021/材料/Smith-2021-A-Study.pdf`，并在 manifest 中记录 provenance=file_content。

## 7. 自查与验收

交付前逐项检查：

1. `inventory.json` 条数 = 输入实际文件数（含不可读文件）。
2. `manifest.json` 每条有 hash、source_path、target_path、metadata、provenance。
3. 所有 `null` 元数据字段都有 `unknown` provenance，无编造值。
4. 输入目录文件数量与哈希在运行前后不变（copy 模式）。
5. `rollback.json` 覆盖全部移动/改名条目。
6. 重复运行产生 `skipped_idempotent` 而非重复文件。
7. `result.json` 计数与清单一致，partial 时 limits 非空。

## 8. 资源与依赖

依赖：Python 3 标准库（hashlib, json, pathlib, shutil, datetime, unicodedata）。PDF 抽取若环境提供工具则使用，不提供则按 `needs_ocr`/`parse_error` 处理，不安装未说明的包。`taxonomy.md` 为主题与标签受控词表，可随包提供或使用默认一级主题（材料、方法、生物医学、计算、物理、其他）。
