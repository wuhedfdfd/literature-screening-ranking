# 文献筛选与智能排序 Skill（v5 · 聚焦版）

## 用途

给 Agent 一批候选文献和研究问题，产出可复核的筛选/排序结果 `result.json`。聚焦一个问题：排除题名命中但实质不匹配的噪声，把真正相关的文献前置，并让每条决定可复核。

## 何时触发

用户给出研究问题 + 候选文献集合，并要求逐条相关性判断、保留/待定/排除分层、核心证据/方法参考/背景分层、去重与版本合并、可解释排序、人工复核优先级。不用于实时数据库检索、全文系统综述、论文写作、预制答案。

## 目录结构

```
SKILL.md                      唯一入口：63 行，规则内联，主流程无外部依赖
references/decision-card.md   可选判定卡：词面诱饵、兜底维度、硬排除、边界案例
scripts/build_result.py       可选：批量构建 result.json（纯标准库）
scripts/validate_result.py    可选：覆盖/排名/契约/凭证校验
assets/result_template.json   字段模板（示意，非答案）
examples/synthetic/           最小可运行示例（合成输入 + 输出 + 校验报告）
SUBMISSION.md                 作品说明与 v1→v5 分数对照
config.json                   依赖与文件清单
GITHUB_URL.txt                公开作品链接
```

## 运行时调用

平台把本目录安装到 `/skills/weekly-skill`。Agent 在 `/input/case.json` 与 `/input/task.md` 读取输入，**直接写** `/app/output/result.json`。主流程不要求运行脚本、不要求中间文件——这是 v4 起相对 v2 的关键简化：少一次完整结构化输出，把预算留给相关性判断本身。v5 沿用该运行流程，规则正文未改。

脚本仍可用，用于需要批量构建或提交前自查的场景：

```bash
python /skills/weekly-skill/scripts/validate_result.py \
  --case /input/case.json --result /app/output/result.json
```

先落盘全量骨架（全部候选 id + `status=partial`），再逐步精修；预算耗尽时磁盘上仍是全量、诚实的部分结果。

## 关键方法

1. **案例标准优先**：先找标注标准/纳排条件，覆盖默认规则；自有标签保留原值到 `relevance_level`。
2. **词面诱饵检测**：题名命中关键词但摘要对象/人群/设计/结局不匹配 → `exclude` + E5 三段式理由；反向也不得压低真正相关的文献。
3. **召回护栏**：去重只减少排名重复展示，所有原始 id 保留在 `member_ids`。
4. **可解释排序**：决策层 → score → evidence_fit → 年份 → 题名 → 原始顺序；同分写 `tie_break_reason`；`core_evidence` 不排在 `pending`/`exclude` 之后。
5. **异常处理**：空集、缺摘要、标注冲突、大量同分、权限异常分别处置，不补造数据。

## 本地自测（合成示例，非官方案例）

```bash
cd submission
python scripts/build_result.py \
  --case examples/synthetic/case.json \
  --findings examples/synthetic/findings.json \
  --out examples/synthetic/result.json
python scripts/validate_result.py \
  --case examples/synthetic/case.json \
  --result examples/synthetic/result.json
```

合成示例含 5 条候选：1 条真正相关、1 条词面诱饵、1 对预印本/正式版重复、1 条元数据缺失。`result.json` 有 4 个工作单元且覆盖全部 5 个原始 id；实际输出与校验报告保存在 `examples/synthetic/`。这只证明流程可复现，不是官方案例结果。

## 依赖与限制

- 仅 Python 3 标准库；无联网、无第三方包。
- 事实范围仅限 `/input` 提供的文件；不补造文献、DOI、分数或 benchmark 结果。
- 提交包只含 UTF-8 文本，无二进制、无符号链接、无凭证。
