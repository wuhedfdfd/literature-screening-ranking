---
name: archive-integrity-ledger
description: 为科研资料（批注产物、PDF、扫描件、网页剪藏、笔记片段）建立可回溯的来源与版本台账：先按内容哈希识别文件身份，再登记元数据与版本关系，重复导入幂等，同名冲突与缺失元数据显式留痕，原始资料只读保全。适用于给定材料目录的清单编目、版本归并、来源核对与交接，不负责批注语义判断、文献检索或学术写作。
---

# 科研资料台账（archive-integrity-ledger）

## 1. 用途与边界

把散落的科研阅读产物变成一个**可交接、可复跑、可核验**的台账：谁给的、什么版本、内容是否相同、元数据缺什么、冲突如何处置。

**做**：输入盘点、文件清点与元数据登记、内容哈希去重、版本关系归并、同名/冲突处置、来源与权限记录、跳过与失败留痕、检索入口（按题型标签、来源、版本、时间）。

**不做**：批注语义判断（“这句为什么重要”）、OCR 结果对错裁决、文献检索与综述、目录治理与长期归档制度建设、删改原始文件。

本题聚焦批注提取、笔记结构化、知识关联与检索；本 Skill 只负责其中**“来源与版本可回溯、重复导入幂等”**这一薄弱处，把其余环节以明确接口留给上层流程。

## 2. 触发条件与输入

**触发**：任务给出材料目录（或文件列表）、要求“整理/编目/盘点/去重/版本/清单/交接/来源核对”，且强调可复跑或可核验时调用。

**输入约定**：
- `/input/case.json`：题面与任务约束（只读）。
- `/input/task.md`：任务说明（只读）。
- 材料目录：由 case.json 的路径字段或 task.md 指明；若干文件，可能含 PDF、扫描件、网页剪藏（html/md）、Word、笔记片段（txt/md/json）、重复下载副本、多版本同名文件。
- `/app/work`：中间产物。
- `/app/output`：最终交付，含 `result.json`。

**只读原则**：输入目录与输入文件一律不写入、不重命名、不删除；一切编辑产物写往 `/app/output` 或 `/app/work`。

## 3. 决策流程

按顺序执行，每一步都可独立复跑。

1. **盘点**：递归列出材料目录下全部文件，记录相对路径、字节大小、修改时间、扩展名。不跟随符号链接；符号链接只记为目标路径字符串。
2. **定身份**：对每个文件算 `sha256`（分块读取，避免大文件内存问题）。**内容哈希即文件身份**：哈希相同视为同一内容，与文件名、路径、时间无关。
3. **分组与版本**：
   - 同哈希多路径 → 同一条内容记录下的多个 `locations`，不新建记录（幂等基础）。
   - 同 `doc_key`（见第 4 节规范键）不同哈希 → 同一条版本组的多个版本，按 (修改时间, 哈希) 排序，最新版标 `head`，其余标 `superseded`；旧版本记录保留，不合并、不丢弃。
   - `doc_key` 不可得时退化为按文件名主干 + 扩展名分组，并在记录里标 `group_basis: "filename"`，注明这是弱依据。
4. **元数据登记**：能读到的字段就登记，读不到的写 `null` 并给 `missing_fields`，**不臆造**。字段集：`doc_key, title, authors, year, venue, language, source, license, pages, byte_size, ext, first_seen, last_seen`。
5. **冲突处置**：
   - 同名不同内容：两条内容记录都保留，各自 `locations` 分开，冲突写进 `conflicts[]`，`type: "name_collision"`。
   - 同哈希不同元数据（例如同一份文件被两处给了不同标题）：不覆盖，写 `type: "metadata_disagreement"`，以首次出现的元数据为 `primary`，其余进 `alternates[]`。
   - 版本关系不自洽（旧版本修改时间晚于 head）：写 `type: "version_clock_skew"`，以哈希与显式版本标注优先，时间仅作参考。
6. **幂等再导入**。以相同输入分别写两个工作目录，按哈希、路径排序后比较 documents。时间戳、来源或权限变化单独列出。按哈希和位置集差异填写 change_log。
7. **检索入口**：从台账自动派生三张索引：`by_doc_key`、`by_sha256`、`by_tag`（tag 来自文件名后缀或题面指定的题型标签，不来自内容语义猜测）。索引规则写明，缺项列为空并说明原因。
8. **失败与恢复**：
   - 文件不可读 / 权限不足 → `status: "skipped"`，记 `error` 与尝试次数，不写“已完成”。
   - 加密或损坏 → `status: "failed"`，记可读到的头若干字节与其哈希（若有），给出恢复建议（如请求可读副本），不擅自解密。
   - 无文本层扫描件：本 Skill 不 OCR，标 `needs_ocr: true`，来源与版本照常登记。此项在本题中属“批注锚点”环节，交上层流程处理。
   - 目录不可写或输出被占：先把台账写往 `/app/work` 的临时文件，再原子改名到 `/app/output`；失败时保留临时文件并在 `status` 中说明。

## 4. 规范键（doc_key）

`doc_key` 取“稳定标识”优先，逐级回退，来源必须记在记录的 `key_basis` 里：

1. `case.json` 或材料目录的清单文件里显式给出的题面 ID（最高优先）；
2. 文件元数据中的 DOI / ISBN / 内部编号（若可从文本头几个字节或文件名中稳定提取，且为正则可复现的规则）；
3. 文件名主干（去扩展名、去 `(1)`/`copy`/`副本`/日期后缀等已知噪声）；
4. 内容哈希前 12 位。

同一 `doc_key` 由不同依据得到时，全部列出（`key_basis: ["manifest", "filename"]`），**不隐式覆盖**。

## 5. 元数据与来源记录格式

每条记录至少含：`doc_key, key_basis, sha256, locations[], versions[], meta, missing_fields, status, uncertainty`。

- `locations`：`{path, byte_size, mtime, ext}` 列表；同哈希所有副本全列出。
- `versions`：`{sha256, label, mtime, note}` 列表；`label` ∈ {`head, superseded, unknown`}。
- `meta.source`：材料来自哪个目录/批次，原样记录，不做解读；权限以 `os.access` 探测结果记录（`readable: true/false`）。
- `uncertainty`：任何弱依据（文件名分组、仅有时间无哈希、缺失元数据）都要在这里点名。

**原始保全**：`locations` 只登记路径与属性，不改动文件；如需副本，复制到 `/app/work/backup/` 并记录源哈希，绝不就地修改。

## 6. 输出与交付验收

`/app/output/result.json`：

```json
{
  "case_id": "<来自 case.json>",
  "skill": "archive-integrity-ledger",
  "skill_version": "1.0.0",
  "run": {"started_at": "", "finished_at": "", "rerun_of": null},
  "documents": [],
  "conflicts": [],
  "skipped": [],
  "failed": [],
  "indexes": {"by_doc_key": {}, "by_sha256": {}, "by_tag": {}},
  "uncertainty": [],
  "change_log": []
}
```

字段名与题面 `output_contract` 对齐；`case_id` 必填。`change_log` 记录本次相对上次台账的增删改（幂等再导入时为空数组）。

**交付验收清单**（每条可独立核对）：

- [ ] 输入路径数等于台账、跳过、失败的去重路径并集大小，每条路径都有处理记录。
- [ ] 每个 `sha256` 可被独立重算，与记录一致。
- [ ] 同哈希副本全部出现在同一记录的 `locations`，未重复建条。
- [ ] 同名不同内容均保留且进入 `conflicts`。
- [ ] 缺失元数据字段列入 `missing_fields`，无臆造值。
- [ ] 跳过、失败项均有 `status` 与原因，未写作完成。
- [ ] 复跑同一输入，`documents` 规范化 JSON 与上次一致。
- [ ] 输出写往 `/app/output`，输入目录未被修改（可用 mtime 与哈希复核）。

## 7. 最小调用示例

**输入**（示意，非正式案例）：

```
/input/materials/
  paper_v2.pdf
  paper_v1.pdf
  paper_v2 (1).pdf        # 重复下载
  notes/annotation_export.md
  scan/annotated_page.png # 无文本层
  locked/encrypted.pdf    # 权限不足
```

**调用方式**：读取 `case.json` 取得材料目录与 `case_id` → 按第 3 节逐步执行 → 写 `/app/output/result.json`。

**示意输出片段**（示例，非正式结果）：

```json
{
  "documents": [
    {
      "doc_key": "paper",
      "key_basis": ["filename"],
      "sha256": "<hash_v2>",
      "locations": [
        {"path": "paper_v2.pdf", "byte_size": 0, "mtime": "", "ext": ".pdf"},
        {"path": "paper_v2 (1).pdf", "byte_size": 0, "mtime": "", "ext": ".pdf"}
      ],
      "versions": [
        {"sha256": "<hash_v2>", "label": "head", "mtime": "", "note": "显式 v2"},
        {"sha256": "<hash_v1>", "label": "superseded", "mtime": "", "note": "显式 v1"}
      ],
      "meta": {"source": "/input/materials", "readable": true},
      "missing_fields": ["title", "authors", "year"],
      "status": "ok",
      "uncertainty": ["doc_key 依据仅为文件名主干"]
    }
  ],
  "skipped": [
    {"path": "locked/encrypted.pdf", "status": "skipped", "error": "permission_denied"}
  ],
  "failed": [
    {"path": "scan/annotated_page.png", "status": "failed", "error": "no_text_layer", "needs_ocr": true}
  ]
}
```

## 8. 边界与不做

- 不解释批注语义、不判定 OCR 对错、不做文献检索、不写综述。
- 不删改、不重命名原始资料；冲突只记录不合并。
- 不臆造缺失元数据；弱依据一律进 `uncertainty`。
- 不声称未执行的效果；无对照即如实说明无对照。
- 只收文本类资源；脚本为纯 Python 标准库，无外部依赖与网络访问。

## 9. 主脚本（可选，纯标准库）

仅当材料目录已核对为普通文件、无符号链接或特殊文件且权限范围明确时，从包根执行 `python3 scripts/build_ledger.py <材料目录> <case_id> --out /app/work/ledger.json`。将占位符替换为实际参数。脚本按文件哈希聚合路径、用文件名推测分组、记录同名冲突。脚本内简写用法以其所在目录为基准。

结果只作初稿。对照独立盘点表补齐未遍历路径，用清单与正文校正 doc_key，逐条登记批注所在文件哈希、页码、框选坐标或原句、颜色及标签。无法锚定的批注单列待核，不跨版本移植坐标。同一 doc_key 有多个哈希时，从 documents 重建版本列表及完整索引，避免单值覆盖。按第 3–6 节补齐冲突、元数据与变化记录后再交付。若不具备运行条件，直接按文字步骤处理。
