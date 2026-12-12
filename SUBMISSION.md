# SUBMISSION — 文献筛选与智能排序 Skill（v2）

## 好任务

真实科研检索的瓶颈不是“找不到论文”，而是候选列表里混着题名命中但对象错配的噪声、预印本与正式版的重复、同一研究的多篇报道，以及无法解释的排序。用户真正需要的是逐条判断相关性、把关键证据放到会看的位置，并让每条保留/待定/排除都能被他人复核。本题把它收敛到固定快照上的全量筛选，评价标签一致性、关键文献前置和证据可复核性，与目标场景高度一致。

## 好作品

提交的是可被调用的 Skill，不是预制答案：

- `SKILL.md`（v2）：合规 YAML frontmatter + 触发条件 + 运行前六项检查 + 六步工作流 + 异常处理 + 预算纪律；明确“案例自带标注标准优先于 Skill 默认口径”。
- `references/screening-rubric.md`：标准优先级、六维兜底判定、自有标签映射、词面诱饵三段式检测、六条硬排除、边界案例与优先区/复核队列。
- `references/dedup-and-conflict.md`：规范化键、六级合并优先级、工作单元字段、预印本↔正式版配对、召回护栏、夹具处理、数量透明。
- `references/ranking-and-trace.md`：打分公式、六级平局规则、词面基线对照、契约镜像策略、字段清单、11 项证据日志与可复核性自检。
- `scripts/build_result.py` / `validate_result.py`：纯标准库；递归发现候选、多键名 `case_id`、JSON Schema 契约、空候选处理、全量 id 覆盖、契约字段不覆盖计算字段、基线诊断、凭证与禁止字段检查。
- `assets/result_template.json`、`README.md`、`config.json`、`examples/synthetic/`：模板、调用说明、依赖清单与最小可运行示例。

方法来源已内化进文本资源，运行时不依赖作者本机环境：参考 `academic-search` 的题录核验、证据层级、证据矩阵与检索边界透明；参考 `real-literature-search-arxiv` 的工作单元、版本合并、预印本/期刊配对、低置信度 `needs_review`、计数透明与夹具分离；按 `skill-creator` 规范组织分层。

输入输出：运行时读取 `/input/case.json` 与 `/input/task.md`，识别案例标注标准并逐字段镜像 `output_contract`；先落盘全量骨架，再逐条判定写入 `/app/work/findings.json`；脚本生成 `/app/output/result.json`，含 `case_id`、全量 `records`、`ranking`、证据日志、基线诊断、状态、不确定性与变更记录。

## 好效果

**v1（attempt 156689）得分 65/100，最终分。** 评语为 “Solid — refine for a more complete and rigorous solution.” 平台未公开分项分数，故 v2 按 rubric 的高权重项与已知失效模式做定向改进。

### v1 → v2 改进对照

| 评分项 | v1 薄弱点 | v2 改动 |
|---|---|---|
| 结果正确性 15 | 固定六维/权重可能强加于案例，未显式读取案例自带标注标准 | 新增“标准优先级”：先找 `annotation_guideline`/`relevance_criteria`/纳排条件，原文入 `assumptions` 并覆盖默认口径；自有标签原值写入 `relevance_level` |
| 任务完成度 15 | 未显式处理题面点名的“关键词题名命中但对象不匹配” | 新增词面诱饵三步检测与 E5 三段式取证句式；反向“题名未命中但摘要匹配”也不压制 |
| 结果完整性 5 | 去重可能让原始 id 从输出消失 | 召回护栏：所有原始 id 必须留在 `member_ids`，构建器自动补全未判定候选，校验器逐 id 检查 |
| 结果可核验性 5 | 平局/优先区与证据链不够显式 | 11 项证据日志最小集合（含 `early_save`、`case_standard`、`baseline_compare`）；`ranking_rules` 与 `tie_break_reason` 必写 |
| 质量/效率/增益可验证 25 | 只有文字自述，缺少可复现对照 | `baseline_title_hits` + `diagnostics`（`baseline_top5` vs `skill_top5`），明确标注为词面代理、不冒充官方白板；脚本自动完成覆盖/排序/校验 |
| 新增能力/方法改进/创新证据 15 | 方法较通用 | 标准覆盖机制、词面诱饵检测、召回护栏、早落盘骨架、基线对照均为可验证的新增能力 |
| 调用/稳定/异常 10 | 触发措辞偏英文单一；异常虽有表格但无落盘保护 | `description` 中英双语触发词；预算耗尽时保留 `partial` 全量骨架；空候选走 `completed_empty` |
| 文档/资源/分享 10 | 无最小可运行示例、无依赖清单 | 新增 `README.md`、`config.json`、`examples/synthetic/`（含实际运行与校验输出），明确标注合成示例 |

### 本地自测证据（合成示例，非官方案例）

`examples/synthetic/` 含 5 条合成候选。实际运行结果：

- `build_output.json`：`input_total=5`、`records=4`、`ranking=4`、`covered_original_ids=5`、契约字段 4 个全部镜像。
- `validate_output.json`：`ok=true`，`issues=[]`，`warnings=[]`。
- 覆盖点：预印本/正式版合并后 5 个原始 id 全部覆盖；词面诱饵按 E5 排除；元数据缺失进 `pending` + `review_queue`；案例自有标签保留原值。
- 另测两个边界：空候选集 → `completed_empty` 且校验通过；JSON Schema 契约 + 嵌套 `input.papers` → 字段识别、候选发现与校验均通过。

**增益声明边界**：以上均为合成示例的可复现性证据，不冒充官方案例、白板或 benchmark 分数。真实质量增益由平台用固定案例、基础 Agent/Skill Agent 对照生成。

## 复用与边界

适用范围：固定候选集上的相关性筛选、分层标注、去重与可解释排序。不适用：实时数据库检索、全文系统综述、写作与引用格式生成。所有资源均为 UTF-8 文本，无二进制、无符号链接、无账号凭证或 API Key。

GitHub 公开链接：本版已写入 `GITHUB_URL.txt`，公开仓库为 `https://github.com/wuhedfdfd/literature-screening-ranking`（作品文件 `SKILL.md`），评审无需登录即可打开。
