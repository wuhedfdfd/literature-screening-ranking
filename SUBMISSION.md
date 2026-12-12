# SUBMISSION — 文献筛选与智能排序 Skill（v4 · 聚焦版）

## 好任务

检索返回的大量候选里，题名带关键词的论文可能用错研究对象或方法，真正有用的证据却排在 40 位以后；筛选过程又常常不可解释。这道题要求交付一个能被 Agent 调用的 Skill，逐条判断相关性、保留复核依据、把关键文献前置，并处理版本重复与冲突。值得做，因为它直接降低人工初筛成本，且结果可被他人复核。

## 好作品

`SKILL.md` 是唯一入口，平台安装到 `/skills/weekly-skill` 后由 DeepSeek Harness 在固定案例上运行。v4 是一个**聚焦版**：只解决题目点名的一个问题——词面诱饵排除 + 关键文献前置，用一条主线直接产出 `/app/output/result.json`。

**输入**：`/input/case.json` + `/input/task.md`。**输出**：单个 `result.json`，含 `case_id`、全量记录、排序、来源定位、状态与不确定性。

**关键流程**：先落盘全量骨架（防预算中断）→ 锁定案例自带标注标准并逐字镜像 `output_contract` → 逐条判定（词面诱饵三段式检测为核心）→ 去重（召回护栏保住所有原始 id）→ 可解释排序（决策层 → 分数 → 证据 → 年份 → 题名，同分写理由）→ 覆盖更新结果。

**适用**：固定候选集上的相关性筛选、分层、去重与排序。**不适用**：实时数据库检索、全文系统综述、论文写作、预制答案。

**为什么从 v2 改成 v4**：题目第 32 行要求「选择一个明确问题，形成能够真实运行的最小成果」，第 21 行明确「不看用了多少特征」；讨论区 S4 分享的 CRANE（ICML 2025）指出强结构化 schema 会挤压推理。v2 是六方向全覆盖、129 行主文件 + 3 份规则 + 双重结构化输出（先写 `findings.json` 再跑脚本）；v1（较简）65 分、v2 64 分，方向上印证了减法的必要性。

- v4 主文件 63 行（v2 为 129 行），规则内联，运行时不强制加载任何 reference。
- 删除 `findings.json` 中间层：Agent 直接写 `result.json`，少一次完整结构化输出，把 64 请求 / 900 秒预算留给「判断相关性」本身。
- 三份规则合并为一份 `references/decision-card.md`，降级为可选资源。
- 脚本（`build_result.py` / `validate_result.py`）、模板与合成示例保留为随包可复用资产，但主流程不依赖。

方法来源已内化为文本：参考 `academic-search` 的题录核验与证据层级、`real-literature-search-arxiv` 的工作单元与预印本/期刊配对、`skill-creator` 的规范组织。运行时不依赖作者本机环境。

## 好效果

三个 attempt 的真实结果：

| Attempt | 版本 | 得分 |
|---|---|---|
| 156689 | v1 | 65.00 |
| 156803 | v2（加字段加脚本） | 64.00 |
| 156957 | v3（v2 + GitHub 链接） | 69.67 |
| v4（本版） | 聚焦减法版 | 待评测 |

**增益声明边界**：v4 的改动基于题目原文、真实分数走势与公开方法论，不冒充官方分项或 benchmark 分数。真实质量增益由平台用固定案例、基础 Agent/Skill Agent 对照生成。合成示例仅证明流程可复现，不是官方案例结果。

## 复用与边界

随包资源：`references/decision-card.md`（判定卡与边界案例）、`scripts/`（纯标准库构建/校验）、`assets/result_template.json`（字段模板）、`examples/synthetic/`（合成输入 + 实际输出 + 校验报告，非官方案例）、`README.md`、`config.json`。仅 Python 3 标准库，无联网、无二进制、无符号链接、无账号凭证或 API Key。

GitHub 公开链接：已写入 `GITHUB_URL.txt`，公开仓库 `https://github.com/wuhedfdfd/literature-screening-ranking`（作品文件 `SKILL.md`），评审无需登录即可打开。
