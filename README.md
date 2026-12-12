# 文献筛选与智能排序 Skill（v2）

## 用途

给 Agent 一批候选文献和研究问题，产出可复核的筛选/排序结果 `result.json`。核心不是“排个序”，而是全量覆盖、逐条理由、来源定位、去重不丢 id、状态与不确定性透明。

## 何时触发

用户给出研究问题 + 候选文献集合，并要求：逐条相关性判断、保留/待定/排除分层、核心证据/方法参考/背景分层、去重与版本合并、可解释排序、人工复核优先级。

不用于：实时数据库检索、全文系统综述、论文写作、预生成答案。

## 目录结构

```
SKILL.md                         入口：触发、工作流、异常处理、纪律
references/
  screening-rubric.md            相关性判定、词面诱饵检测、标签映射、优先区
  dedup-and-conflict.md          工作单元、预印本/正式版、召回护栏、夹具
  ranking-and-trace.md           打分、平局、基线对照、字段清单、自检
scripts/
  build_result.py                纯标准库：发现候选 → 全量覆盖 → 排序 → 契约镜像
  validate_result.py             纯标准库：覆盖/排名/契约/凭证检查
assets/result_template.json      字段模板（示意，非答案）
examples/synthetic/              最小可运行示例（合成输入 + 实际输出 + 校验报告）
SUBMISSION.md                    作品说明与 v1→v2 改进对照
config.json                      依赖与文件清单
```

## 运行时调用

平台把本目录安装到 `/skills/weekly-skill`。Agent 在 `/input/case.json` 与 `/input/task.md` 读取输入，在 `/app/work/findings.json` 写逐条判定，然后：

```bash
python /skills/weekly-skill/scripts/build_result.py \
  --case /input/case.json \
  --findings /app/work/findings.json \
  --out /app/output/result.json

python /skills/weekly-skill/scripts/validate_result.py \
  --case /input/case.json \
  --result /app/output/result.json
```

先落盘完整骨架（全部候选 id + `status=partial`），再逐步精修；预算耗尽时磁盘上仍是全量、诚实的部分结果。

## 关键方法

1. **案例标准优先**：先找 `annotation_guideline` / `relevance_criteria` / 纳排条件，原文写入 `assumptions` 并覆盖 Skill 默认口径；自有标签保留原值到 `relevance_level`。
2. **词面诱饵检测**：题名命中关键词但摘要对象/人群/设计/结局不匹配 → E5，写“题名命中词 / 摘要证据 / 结论”三段式。
3. **召回护栏**：去重只减少排名重复展示，所有原始 id 必须保留在 `member_ids`，校验器逐 id 覆盖检查。
4. **可解释排序**：决策层 → score → evidence_fit → 年份 → 题名 → 原始顺序，任何同分写 `tie_break_reason`；`core_evidence` 不排在 `pending`/`exclude` 之后。
5. **基线对照**：`baseline_title_hits` 是纯词面代理，`diagnostics` 给出 `baseline_top5` 与 `skill_top5` 差异，明确不是官方白板分数。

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

合成示例含 5 条候选：1 条真正相关、1 条词面诱饵、1 对预印本/正式版重复、1 条元数据缺失。`result.json` 有 4 个工作单元且覆盖全部 5 个原始 id；实际输出与校验报告已保存在 `examples/synthetic/build_output.json` 和 `validate_output.json`。

## 依赖与限制

- 仅 Python 3 标准库（`argparse`、`json`、`re`、`sys`、`datetime`），无需联网、无需第三方包。
- 事实范围仅限 `/input` 提供的文件；不补造文献、DOI、分数或 benchmark 结果。
- 提交包只含 UTF-8 文本，无二进制、无符号链接、无凭证。
