# SUBMISSION — academic-writing-with-provenance

## 好任务
学术写作中，模型最容易“写得像但回溯不上”：数值、样本量、图注、作者、DOI 被顺手补全，引用与论断错配，章节缺项被静默省略。此题要求保留来源与可编辑，正是把“写得出”升级为“回得去”。

## 好作品
本 Skill 用五步主流程：
1. 材料索引 → `M-/D-/F-/R-/C-` 五类稳定 id，并预检材料卡是否可读；
2. 写作前按四类触发规则登记问题，不生成无证据的“建议核验”；
3. 写作时每句事实性论断强制挂来源标签，引用仅在其真正支撑论断时挂；
4. 章节契约核对，缺项写占位块而非省略；
5. 一致性检查并输出 `draft.md` / `evidence_map.md` / `review_notes.md` / `result.json`。
配套 `check_materials.py` 和 `check_consistency.py`，仅用 Python 3 标准库。输入：`/input/case.json` + `task.md` 与所附材料。输出：可编辑 Markdown 稿件 + 逐条来源映射 + 缺口/冲突清单。适用：有给定材料的学术写作、改写、校对、结构化；不适用：无材料自由创作、需联网检索、高风险实验设计。

## 好效果
本次改动没有改变 check_consistency.py 的核心逻辑，只增加了材料卡可读性预检和问题触发规则。
本地对三组合成文件执行 check_consistency.py，正常、冲突和新变体三组检查均通过；check_materials.py 对正常、空来源和重复 id 三组材料的预期状态也一致。这些脚本测试未覆盖官方固定案例、完整 Agent 执行或平台评分，无法据此推算正式分数。
