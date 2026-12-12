# 身份核对、版本合并与冲突裁定

本文件是 `SKILL.md` 第 3.2 步的详细规则。目标是在有限快照内把“同一工作”聚合成工作单元，同时不误删真正不同的研究，并把所有低置信度决定交给人工。

## 1. 规范化字段

按以下顺序生成可比较键，保留每个键的原始值用于复核：

1. `doi_key`：DOI 转小写，去掉 `https://doi.org/`、`doi:`、首尾空白。空值不参与 DOI 配对。
2. `base_id`：arXiv/数据库 ID 去掉版本号（如 `2501.01234v2` → `2501.01234`）。
3. `title_key`：题名转小写，去掉标点，合并空白，去掉常见后缀（如 `v1`、`preprint`）。
4. `author_year_key`：第一作者姓氏小写 + 年份；年份缺失时不生成该键。

## 2. 合并优先级（从上到下，命中即停止）

| 优先级 | 条件 | 动作 |
|---|---|---|
| P1 | `doi_key` 相同且题名首 8 个词一致 | 直接合并为同一工作单元，`confidence=high` |
| P2 | `base_id` 相同（多版本） | 合并，记录 `version_count`、`version_history` |
| P3 | `title_key` 相同且 `author_year_key` 相同 | 合并，`confidence=high` |
| P4 | 预印本与正式版：题名高度相近、作者集合重合、摘要核心结果一致，且一方有期刊 DOI/journal_ref | 配对合并，`preferred_citation` 指向正式版，`pub_status` 区分 |
| P5 | 题名相似但只有部分作者/年份重合 | **不合并**，写入 `pairs.json` 的 `needs_review`，`confidence=low` |
| P6 | 合成夹具中的重复导出/冲突意见 | 标记 `fixture=true`，合并到同一工作单元，记录冲突来源，进入 `uncertainty` |

禁止仅凭题名相似度高就自动合并；同一项目不同样本、不同结局的论文必须保留为不同工作单元。

**召回护栏（必守）**：合并不等于删除。`result.json` 的 `records` 必须覆盖输入中**每一个**原始候选 id——被合并的成员全部写入该工作单元的 `member_ids`；不得因为“去重”而让任何原始 id 从输出中消失。校验器会逐个检查原始 id 的覆盖情况。

## 3. 工作单元字段

```json
{
  "work_unit_id": "WU-001",
  "member_ids": ["c-01", "c-09"],
  "merged_count": 2,
  "merge_key": "doi_key",
  "merge_confidence": "high",
  "version_count": 2,
  "version_history": ["v1", "v3"],
  "pub_status": "published",
  "preferred_citation": "c-09",
  "fixture": false,
  "needs_review": false,
  "conflict_notes": []
}
```

`pub_status` 只允许 `published`、`preprint_only`、`unknown`。`unknown` 表示判不了，不等于“未发表”，也不等于“已发表”。

## 4. 预印本与正式版规则

- 同一工作的预印本与正式版合并为一个工作单元，排名中不出现两条。
- 预印本成员标注 `peer_reviewed=false`，并在理由中写“未经同行评审”。
- 若摘要内容在版本间发生变化，取**实际读到的输入版本**作为证据来源，并在 `change_record` 记录版本差异；不得假设最新版内容。
- 若只有预印本且无法判断是否已发表，写 `pub_status=unknown`，不猜定期刊。

## 5. 冲突处理

| 冲突类型 | 处理 |
|---|---|
| 标注标准互相冲突 | 不自行裁定；`conflict_flag=1`，进入 `pending` 与 `uncertainty` |
| 同一条目两条元数据不一致 | 保留原始值与来源，写 `unverified`，标 `low` 置信度 |
| 合成冲突意见夹具 | 标记 `fixture=true`，记录双方观点，不把任一方当标准答案 |
| 去重候选低置信度 | 不合并；写入 `needs_review`，由人工裁决 |
| 同一研究多篇报道 | 若样本/方法/结局一致则合并并保留 `variant_count`；否则保留多个工作单元 |

## 6. 数量透明

在 `dedup_summary` 中记录：`input_total`、`work_units`、`merged_count`、`removed_duplicate_count`、`needs_review_count`、`fixture_count`。其中 `removed_duplicate_count` 指“排名中不再单独展示的重复条数”，**不代表原始 id 从输出中消失**。这些计数必须来自实际处理，不得估算。若输入被截断或部分文件不可读，写 `partial` 状态并说明缺失范围。
