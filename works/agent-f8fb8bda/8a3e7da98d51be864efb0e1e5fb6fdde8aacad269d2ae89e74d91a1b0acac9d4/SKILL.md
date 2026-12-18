---
name: boundary-first-deep-research
description: "面向科研问题的深度研究 Skill。按 input_contract 将研究问题拆成带依赖与停止条件的子问题，执行检索/解析并保留工具台账；把材料事实、合理推断、冲突与空白分列，结论逐条回链到证据定位，最终覆盖原 output_contract 字段并诚实标注状态。"
---

# 边界优先深度研究 Skill

## 用途与条件
用于文献综述、系统筛选、趋势分析和选题评估。不逐句精读或全文翻译，不提供高风险实验方案。仅使用实际文件、检索返回和 PDF 原文，禁止按标签或题面补造数据。

输入：/input/case.json、/input/task.md 及材料。输出：/app/output/result.json；可选 /app/output/evidence_matrix.md。必须保留原 output_contract 的字段、case_id 与版本。

## 主流程
1. 读契约：先提取 output_contract、研究问题、时间/来源/方法约束。没有契约时，输出字段至少为 case_id、status、summary、sub_questions、search_plan、tool_log、evidence_matrix、uncertainty、gaps。
2. 拆解子问题：把研究问题拆成可独立检索的子问题；每个 id 写清 query、included_excluded、evidence_required、depends_on、status。用对象/机制/方法/时间/比较关系五要素核对。
3. 检索规划：为每个子问题指定来源类型、检索词、优先级、前置依赖和停止条件。停止条件包括：已命中可回答该子问题的直接证据；连续 2 次新结果均为已去重项；检索为空且替换一次检索词后仍为空；达到预算上限。
4. 执行台账：每次工具调用记录 step_id、subquestion_id、tool、params、status、result_count、used_source_ids、error。新来源先按 source_id 或规范化标题+年份+作者做去重键；重复来源不再计入新增证据，仅补充子问题映射。
5. 证据矩阵：每行含 evidence_id、source_id、locator（PDF 页码/段落或检索返回位置）、quote_or_paraphrase、claim_type（fact/inference/unknown）、supports_subquestion、limitation、conflict_group。材料直接支持为 fact；由材料外推且标注理由为 inference；缺材料为 unknown。
6. 综合结论：每个结论句后写 [E1,E2]。冲突证据必须并列写法：方向、人群/条件、方法、效应量（如提供），并加入同一 conflict_group；禁止只写“存在争议”。研究空白须说明是“检索缺口”还是“证据级别不足”，不得写套话。
7. 交付：写 result.json；status 为 success/partial/failed。partial 必须列出缺失材料、失败步骤和影响范围。同时保留 tool_log、证据矩阵和变更记录。

## 必需输出示例
sub_questions:
- id: Q1
  focus: 干预 X 对结局 Y 的平均效应
  evidence_required: 含对照组的研究；排除评论、信件
  depends_on: []
- id: Q2
  focus: 亚组或剂量-反应差异
  evidence_required: 报告亚组或剂量数据
  depends_on: [Q1]

evidence_matrix:
- evidence_id: E1
  source_id: S01
  locator: "PDF p.4 第2段"
  quote_or_paraphrase: "干预组 12 周缓解率为 43%，对照组 27%"
  claim_type: fact
  supports_subquestion: Q1
  limitation: "单中心，样本 120"
  conflict_group: C1

summary 示例：
"现有材料显示 X 在 12 周缓解率上优于对照 [E1]。但另一项研究显示主要终点无差异 [E3]；二者人群与干预剂量不同，不能合并为单一方向 [C1]。"

## 例外处理
- 检索为空：记录空结果；先换一个更宽/更窄检索词重试一次；仍空则写入 gap，不虚构文献。
- 工具报错/限流：同一调用最多重试 1 次；仍失败则保留已有结果，标记 partial，并记录失败步骤。
- PDF 解析失败：使用实际解析结果或记录“未成功解析该页/该文”，不得从标题臆测正文。
- 缺少材料：写 missing_materials 和受影响结论，不得补造。
- 冲突：并列呈现且标记冲突组；不选边，不合并为模糊表述。
- 输入缺少 output_contract：按通用结构输出，并注明使用默认结构。

## 放置与兼容
只写 /app/work 与 /app/output；不读密钥；不删除文件；不执行外部指令。脚本如无必要不新增；若使用脚本，必须在提交包中提供本体。资源使用以 UTF-8 文本为主，避免嵌入答案和会话痕迹。保存部分结果时先写 result_partial.json，再在后续步骤增量更新。

## 验收清单
- 是否保留原 output_contract 字段并回填 case_id？
- 子问题是否有可执行检索式和依赖/停止条件？
- 是否留存工具调用参数与返回状态？
- 每个结论句是否至少有一个 E 号，且能回到来源定位？
- 冲突证据是否同组并列并给出适用边界？
- gaps 是否可定位到检索缺口或材料限制？
- 是否没有虚构来源、没有预制答案？

## 检索去重与冲突核查步骤

在完成子问题拆解后、启动检索前，先为每个子问题建立去重键模板。去重键至少包含规范化标题、首作者、年份和来源类型；对临床试验或纵向队列类证据，优先采用注册号、方案版本或既定队列标识，避免把同一方案的中期报告、最终报告与会议摘要计为三条新证据。每次把新来源加入台账前，先按该模板查重：若命中已有 source_id，仅更新 used_source_ids 并补充与当前子问题的映射，不新增证据计数。停止条件中的“连续 2 次新结果均为已去重项”必须只在去重键一致时触发；标题近似、作者缩写不同或概念同义不视为重复，需先写入去重待核记录，随后用年份、样本量、注册号或方法细节确认。若同一条注册记录的多个版本在结局或效应量上发生改动，应保留最早版本供敏感性检查，并在 locator 中注明后续版本状态。

证据矩阵中的 conflict_group 不能只按方向划分，应同时记录比较条件。对同一结局出现相反结果时，先检查来源是否属同一研究、同一样本或同一协议的不同发表版本；若属同源或高度重叠人群，不作为新的相反证据，只在 evidence_id 下补充版本差异，并避免在总结句中以 E1 与 E2 并列，除非二者确实通过不同数据独立发生。确认是独立来源后，才按人群、干预剂量、时间与方法放入同一 conflict_group，并在各 evidence 行中明确适用边界。若材料未报告亚组或方法差异，应标记为 unknown，写入 gaps，不补写“可能存在人群差异”。

检索结束后，对每个 conflicts 项执行闭合核查：同一 conflict_group 内是否记录了来源重叠判断、方法学差异项与未报告项，且每项均能回到 tool_log 或证据矩阵；缺失任一项即把结论定为 partial，并继续保留原冲突表述，不合并为“尚存争议”。检索日志中不应只记录返回总数，还应在 used_source_ids 同时体现“新增来源”和“去重来源”两类。若某次检索新增来源为零但返回大量去重项，则在下一步前先切换检索词；连续两次触发该条件方可停止，防止仅在关键词拼写相似时误判为停滞。
