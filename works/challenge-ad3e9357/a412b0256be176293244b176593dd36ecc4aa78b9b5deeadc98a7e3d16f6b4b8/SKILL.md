---
name: patent-literature-search-evidence-chain
description: 面向专利与技术文献检索的 Agent Skill。读取 /input/case.json 与 task.md，只使用输入授权来源和真实文件；产出可复核的候选集、检索式、号码规范化、去重/同族/版本合并依据、法律状态核验、授权边界分级、覆盖率可证分母与异常说明，并写入 /app/output/result.json。适用于查新、专利族定位与主题检索，不替代法律判断。
---

# 专利与技术文献检索：证据链 Skill

## 0. 启动与最小交付

1. 实际输入读取 `/input/case.json`、`task.md`；如存在 `environment/resources.yaml`，一并读取并登记可用工具、来源和限制。
2. 解析 `output_contract` 并保留其全部字段；启动时立即创建 `/app/output/result.json` 骨架，写入 `case_id` 与 `status` 为运行中，后续每完成一步就落盘覆盖或追加。
3. 工作目录为 `/app/work`；部分结果、记录和日志放这里，最终可编辑结果放 `/app/output`。
4. 最终必须把原 `output_contract` 要求的字段全部回填到 `/app/output/result.json`；JSON 必须可解析且闭合。

## 1. 来源范围与事实边界

只使用输入中列出的来源、`/input` 下实际文件与题面明确可读的公开材料；不得把领域标签当内容，不得联网抓取受限库，不得假设缺失字段。

针对本题固定案例的事实边界：
- 提供专利记录与科学对比论文时，必须解析实际 PDF、文本或其他真实文件，不使用预提取的答案层。
- USPTO facsimile 等扫描或 OCR 材料要保留页边界与 OCR 不确定处；不得把跨页文本自动拼成完整权利要求。
- 观察到的专利链接或引用不自动构成穷尽同族或相同权利要求范围；族范围只写到有证据的部分，并用 simple 或 extended 口径说明。
- 当前官方法律状态未知时写 unknown 或 needs_official_check，不推断有效或失效。
- 对受限来源只记录存在性和指针，不展示原文；许可层级为 red 或 yellow 的要降级。

## 2. 检索范围与截止日期

写出研究对象、检索面和 search_cutoff。截止日期未给定时用运行日期推定并标注。截止日期决定可证分母；不能把全库估计当分母。

## 3. 号码规范化

对每个号码生成规范化记录，字段包括原始串、规范化串、号码类型、规则、置信度和备注。去空格、连字符与斜杠；保留国家或组织代码；区分公开号、申请号、授权号、优先权号；无法判定标 unknown 并进入人工复核。公开号、申请号、授权号禁止互换。

## 4. 建检索式

号码型用规范化号码及其优先权或申请号入口取回著录项。主题型至少给两个维度组合，写成可读布尔式；专利文献与技术文献分开建式。每条查询登记 query_id、表达式、来源、字段、执行时间和命中数。无命中也要保留该查询。

## 5. 取回候选并绑定来源

每条候选记录必须保留：record_id、source_name、source_native_id、country_code、source_version、query_id、retrieved_at、raw_locator。record_id 由 source_name 加 source_native_id 加 country_code 生成，不得用跨库归一化后的公开号单独充当标识。raw_locator 要能复核到文件、页码、条目或偏移。字段抽取区分源原值与规范化值。

## 6. 去重、同族与版本合并

去重键优先级：规范化公开号不含 kind code 加申请号加国别；申请号加优先权日；优先权号集合。kind code 不作为去重键；A1 或 B2 等不同公布阶段保留为同一逻辑专利的多个版本记录。同族以优先权集合交集为主证据，申请号一致为辅证；分 simple 与 extended，每组记录 family_key、member_ids、basis、scope、confidence。版本合并不丢失任一版本号与 claims 出处；不得用后公布阶段权项代替前阶段权项。任何合并必须列出被合并 id 与保留 id。

## 7. 法律状态核验

每条状态记录 record_id、status、status_date、source、source_type、queried_at、lag_risk、conflict_flag。只有来源标为官方登记或输入明确授权才可给确认强度；转载页面只记线索并标 needs_official_check 为 true。冲突并列保留，conflict_flag 为 true。状态滞后风险必须写明。

## 8. 授权边界与降级

每个来源记录 license_name、allowed_fields、display_scope、retention、tier。red 只出存在性与指针；yellow 只出元数据摘要；green 可出结构化元数据。受限库不抓取、不展示原文，不把二手聚合站写成官方著录项。

## 9. 排序、筛选与反例

排序前先剔除 red 记录，red 进入单独 withheld 清单并注明权限原因。剩余记录按证据强度、相关性维度数、时间窗口、record_id 稳定排序。每条结果给 relevance_basis；被筛掉的给 exclusion_reason。至少保留一条反例或边界条目，说明未入选原因。

## 10. 覆盖率与可证分母

分母来源只能是输入给定号码数、指定来源在截止日期内可枚举命中数或明确检索式返回集。每个分母登记 denominator_id、definition、count、evidence_locator。覆盖率等于已处理且留证条目除以可证分母；分母不可证时 coverage 为 null 并说明原因。

## 11. 异常与遗漏

逐类记录无命中、鉴权失败、限流、字段缺失、权限不足、状态冲突、同族口径不明、疑似类型混淆、疑似版本越界。每类标已完成或未完成与人工复核入口。空结果只写在该来源该检索式下未命中，不补造。

## 12. 输出

写入 `/app/output/result.json`，顶层含原 output_contract 全部字段，并至少包括 case_id、status、search_scope、candidates、queries、coverage、exceptions、uncertainty。缺失字段写 null 并在 uncertainty 说明。同时按需生成 run_log.md 和 evidence.md；Office 或图类产物另存 PDF 或 PNG 预览。结果状态 complete 表示所有必须步骤完成且 JSON 闭合；partial 表示保留部分结果并说明未完成；failed 表示无法得到可用结果并写原因。

## 13. 最小调用示例（示意）

输入片段：seed_numbers 示例为 US 2021/0123456 A1，search_cutoff 为 2024-06-30。处理：规范化为 US20210123456A1，number_type 为 publication；以优先权号找同族，simple 口径记 2 成员，extended 记 3 成员；状态来源为聚合页则 needs_official_check 为 true。输出示意：coverage.denominators 中 D1 定义输入 seed 数，count 为 1，evidence_locator 指向 case.json.seed_numbers，value 为 1.0。此段为接口示意，不代表正式案例结果。

## 14. 失败处理与验收

失败处理：输入缺失则记缺失并降级；来源不可读则记 auth_failed 或 rate_limited，保留已完成部分；无命中则写空结果不补造；号码无法判定则 unknown 进入人工复核；族或状态冲突则并列保留。运行中随时先落盘部分 result.json 再增量完善；禁止用占位文本冒充实际取回结果。

验收自查：
1. case_id 与输入一致；JSON 可解析且闭合。
2. 每条候选有来源、版本、检索式、取回时间和定位符。
3. 每个号码有规范化记录；公开号、申请号、授权号未混用。
4. 每个族或合并有 basis 与口径；能反查被合并 id。
5. 每条状态有来源类型与查询日；转载不作登记依据。
6. 每个分母有 count 与 evidence_locator；否则 coverage 为 null。
7. 至少一条反例或边界条目。
8. 异常逐类给出已完成或未完成。
9. 不含凭证、不展示受限原文、不写未运行的分数。

## 15. 依赖与限制

仅依赖标准文本处理与输入中提供的真实文件；不假设联网可达，不抓取受限库。字段口径与族判定规则按本文件；版本修改记入 change_log。后续修改不得删除来源定位、去重依据和可证分母检查。