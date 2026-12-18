---
name: weekly-literature-tracker
description: 面向“最新文献发现与追踪”的可复核增量追踪 Skill。以固定时间窗、稳定去重键与快照水位，产出相对上一次快照的新增/更新/撤回清单，并给出可回放的证据。适用于订阅式定期检索、增量识别、去重合并、提醒抑制与失败重试，不用于全文阅读、自动综述或未经授权的定时抓取。
---

# 最新文献发现与追踪 Skill

## 1. 用途与边界

本 Skill 把“主题检索”升级为“可复算的追踪链路”：配置订阅 → 按固定窗口检索 → 与上一次快照比对 → 产出新增/更新/撤回清单 → 按抑制规则提醒 → 记录证据。

核心目标不是抓得多，而是每个“新”都可证：用什么键去重、和哪个快照比较、为什么归为新增/更新/撤回、为何不重复提醒。

不做的事：不读全文、不写综述、不做科学结论判定、不进行未授权抓取、不编造元数据。缺失就写缺失。

## 2. 调用方式

Agent 在收到 /input/case.json 与 task.md 后：

1. 读取真实输入文件，不依据文件名或标签假设内容。
2. 从 case.json 抽取：订阅主题、来源集合、窗口起止与时区、上期快照路径（若有）、相关性判据。
3. 在工作目录按 §5 建表、合并、比对，保留原记录行号与输入快照。
4. 将结果写入 /app/output/result.json，字段覆盖原始 output_contract 并含 case_id。
5. 状态、来源定位、不确定性与变更记录必须同时输出。

首次订阅无上期快照时，标注 `baseline.present=false`。只将合格且未撤回、非更正的首窗条目标为 new。快照损坏按 §7 处理。

## 3. 输入契约

case.json 需提供（缺失按 §7 处置）：

- case_id：字符串，原样回填。
- topic：订阅主题文本。
- sources：来源列表，每项含 name 与可选 query。
- window：{start, end, tz}，ISO8601；tz 默认 UTC。
- snapshot_prev：上期快照文件路径（可为空）。
- relevance_criteria：排序/筛选依据文本。
- records 或来源快照为实际检索材料。每条可含 title、doi、arxiv_id、source、journal、authors、published、updated、version、type、url、status。
以上是字段示意，按实际输入与 output_contract 映射。没有内联记录时，先读 sources 对应的授权快照或指定检索接口。记录查询式、时间范围、分页游标和返回条数。没有可用来源时报告失败，不能报空窗。

## 4. 输出契约

result.json 至少包含：

- case_id, status(ok|partial|failed), status_reason
- window{start,end,tz}
- baseline{present,path,key_count}
- new_items[], updated_items[], retracted_items[], duplicate_groups[]
- excluded[]（含原因：window_out、not_relevant、duplicate、metadata_missing）
- notices[]（受抑制规则影响后的提醒）
- evidence{dedup_key_rule, window_rule, sort_rule, per_item_provenance[]}
- counts{raw,kept,new,updated,retracted,excluded,duplicates,unchanged}
- uncertainty[], change_log[]

每条候选文献必须携带：stable_key、dedup_key、primary_source、provenance(sources+原生 id)、relevance_basis、window_check。

## 5. 增量判定与快照更新

这是需要被重放核验的核心流程。工作区中为每个来源建表，每行保留来源、原始 ID、原始日期、记录位置和下列判定。输入快照只读。

1. 归一化：标题转小写、去标点与多余空白、Unicode NFKC；作者提取“姓, 名首字母”供弱键使用。
2. 稳定去重键 stable_key：按优先级生成，不要混合使用不同层级。
   - `doi:<norm_doi>`：DOI 归一为小写、去空格，并匹配 `10.\d{4,9}/\S+`。
   - `arxiv:<id_without_version>`：arXiv id 去除末尾 `vN` 与多余空格。
   - `weak:<norm_title>|<first_author_surname>|<year>`：仅在无 DOI、无 arXiv 或两者均不能解析时使用。
   dedup_key 记录实际用于合并的键。一个条目可以同时保留 doi 与 arxiv，但 stable_key 只按上述优先级取一个，避免同一记录用两个主键造成重复。
3. 别名表 alias_map：将本窗与上期的 DOI、arXiv 和版本关联成同一条目，格式为 `{stable_key:{"doi":...,"arxiv":...,"versions":[...]}}`。两种编号共现时保留两者；不同 DOI 不凭标题合并。标题弱键仅在三个组成项完整且无强标识冲突时使用。疑似冲突写入 uncertainty，不强行合并。
4. 将起止时刻和事件时间统一成 UTC，以 [start,end) 筛选。分别记录 published、updated、indexed 时间。仅入库时间在窗内的旧文献标为 delayed_indexing，单列补抓依据。逐条记录 relevance_basis：命中了哪些 relevance_criteria，若判定无关则记录理由。
5. 对同一 stable_key 内部的多个来源、多个版本记录，按版本优先级选择最新可信记录：正式版 > 预印本修订版 > 预印本首版；同版本按事件时间、来源优先级、原始 ID 稳定排序。保留各成员与来源映射。
6. 增量分类互斥：对每个 stable_key，先查上期 alias_map：
   - 上期存在且当前为 retract/correction：归 updated 或 retracted，不归 new。
   - 上期存在且版本变化：归 updated。
   - 上期存在但状态未变：归 unchanged，不重复提醒。
   - 上期不存在且非撤回/更正：归 new。
   已撤回且未变的条目不再提醒。来源内发现的旧版不得覆盖新版。
7. 先按事件时间降序，再按 relevance 命中数降序、来源优先级与 stable_key 排序。用 `case_id|stable_key|事件类别|版本或事件时间` 构造提醒键。查历史提醒键阻止重复通知，再应用 suppress_window。新撤回单独列为高优先级；空窗 notices 为空。仅输出提醒建议，不发送。
8. 分来源保存成功水位与下窗快照，包括 alias_map、stable_key 集合、事件状态和提醒键。仅在该来源所有分页成功后推进到 end。失败时保留旧水位与已处理页，重试从上个成功游标开始，重叠页按原始 ID 和版本去重。
9. 先对原始行分两层计数：原始行分为排除行和符合条件行；符合条件行内部去重后每组保留一条，其余计入 duplicates；保留行再分成 new、updated、retracted、unchanged。输出前核对 raw = excluded + duplicates + kept，且 kept = new + updated + retracted + unchanged。

## 6. 具体示例（示例，非正式结果）

输入（节选，示意）：

```json
{"case_id":"demo","topic":"graph neural network for materials",
 "window":{"start":"2024-01-01T00:00:00Z","end":"2024-02-01T00:00:00Z","tz":"UTC"},
 "snapshot_prev":null,
 "records":[
   {"title":"A GNN Method","doi":"10.1234/abc","source":"crossref","published":"2024-01-10","version":"1"},
   {"title":"A GNN Method","doi":"10.1234/ABC","source":"arxiv","published":"2024-01-10","version":"2"}
 ]}
```

假设两条记录都符合主题。归一后 DOI 相同，stable_key 均为 `doi:10.1234/abc`，两行合并，最终保留 arxiv 来源 version=2 的记录。

示意输出（节选，示意）：

```json
{
  "case_id":"demo",
  "status":"ok",
  "counts":{"raw":2,"kept":1,"new":1,"updated":0,"retracted":0,"excluded":0,"duplicates":1,"unchanged":0},
  "new_items":[{"stable_key":"doi:10.1234/abc","dedup_key":"doi:10.1234/abc","primary_source":"arxiv","window_check":"in"}],
  "duplicate_groups":[{"stable_key":"doi:10.1234/abc","members":["crossref:10.1234/abc","arxiv:10.1234/abc"],"merged_version":"2"}],
  "evidence":{"dedup_key_rule":"doi>arxiv>title+first_author+year","window_rule":"[start,end) by tz","sort_rule":"recency>relevance>source_rank>stable_key"}
}
```

该输出仅为接口与流程示意，不冒充任何正式案例结果。

## 7. 异常处理

- 日期缺失：不猜测，归入 excluded.metadata_missing 并记 uncertainty。
- 时区错位：以 window.tz 解释 naive 时间；若记录显式带偏移，先转 UTC 再判定。
- 完整查询无返回时 status=ok，counts 全零，notices 为空。若有返回但均被排除，保留真实 raw 与 excluded。
- 已指定的上期快照缺失或损坏时标 partial，保留本窗候选并暂停增量提醒和水位推进。
- 来源限流/超时/改版：该来源标记 failed，其余来源照常产出，status=partial。
- 撤稿与更正：status 含 retract/correction 时单独归入 retracted 或 updated，不混入 new。
- 强标识冲突：同一 DOI 指向不同标题或作者时，不自动合并，写入 uncertainty 并保留双方记录。

## 8. 自查清单

- 上期快照键数量与 baseline.key_count 一致。
- 窗口 [start,end) 连续：前窗 end 等于本窗 start。
- 每条候选都有 stable_key、dedup_key、provenance、window_check。
- raw = excluded + duplicates + kept，kept = new + updated + retracted + unchanged，按互斥分类复算。
- 同一输入、同一上期快照重跑，核对 stable_key、alias_map、提醒键和分类是否一致。
- 检查预印本转正式版是否只记 updated 一次；撤稿/更正是否未混入 new；不同 DOI 是否未被标题误并。
- 所有不确定项写入 uncertainty，无编造来源。

## 9. 不可复算场景下的通用核查步骤

当时间窗边界、来源分页和版本状态同时参与判定时，增量结果容易在“应该由哪一层规则负责”上产生歧义。为避免把实现错误当成规则缺口，执行增量判定前应按以下顺序补齐事实并逐项核查。

1. 为每条来源原始记录生成事实层字段：`raw_id`、`source`、`fetched_cursor`、`event_time_utc`、`event_kind`（published、updated、retracted、correction、indexed）、`stable_key_candidate`、`window_qualification`。同一来源同一 `raw_id` 在任何页中出现多次时，只允许保留首次出现的事实，后续出现作为重复页证据单独记录，不覆盖事实层。
2. 先单独判断窗口资格，再执行合并。`window_qualification` 只能取 `in`、`out`、`metadata_missing` 三个值；`event_time_utc` 缺失时不得用抓取时间或排序位置替代。窗口资格完成后，再生成 stable_key 与 alias_map。任何先合并再判断窗口的做法都应在 `uncertainty` 中标注，因为它可能把窗口外旧记录合并进窗口内新记录。
3. 对每个 stable_key 建立成员表，成员表必须包含来源、原生 ID、事件类型、事件时间和页游标，而不是只保存一个“主记录”。主记录选择规则可以变化，但成员表不允许在跨库合并后丢弃。若预印本和正式版分属不同来源，成员表应同时存两个来源；若同一来源分页重试导致同一条记录出现两次，应保留首次游标，并在 `evidence.per_item_provenance` 中列出来源原生 ID，而不是只列主记录来源。
4. 发生跨页或跨库合并时，先核验幂等条件：对任意两个批次，若重叠成员集合相同，则合并后的 stable_key 集合、每组成员集合和提醒键必须相同。若重叠成员集合相同但 stable_key 不同，应停止分类并报告强标识解析不稳定，不得用重新排序掩盖。
5. 对撤回和更正单独建立事件优先级检查：同一 stable_key 在当前窗口同时出现 `retracted`、`correction` 和普通 `updated` 时，最终分类只能为 `retracted` 或 `updated`，且必须在 `change_log` 中保留完整事件序列。禁止因为撤回记录来自低优先级来源而把它归入 `new`；禁止因为更正记录与正式版共存而自动忽略。
6. 核对计数前，先按来源重放页推进记录：每个成功页必须有 `fetch_succeeded=true` 和对应的下一游标；同一来源同一窗口不得同时存在“已推进到 end”和“失败重试中”两种状态。若发现页游标缺失但结果仍包含该来源，需在 `uncertainty` 中说明该来源的覆盖边界不可证。
7. 完成分类后，对 `new_items` 中的每条记录检查是否存在相同 stable_key 的上期记录。若上期快照中已有该 stable_key，但当前记录因事件时间缺失被放入 `new`，应改标 `metadata_missing` 并暂停该条提醒。对 `updated_items` 中的每条记录检查是否确实发生了版本或状态变化；仅来源变化不构成 updated。对 `retracted_items` 中的每条记录检查撤回事件是否在当前窗口内；若撤回事件在窗口外但状态首次在本窗口被索引，应归为 `delayed_indexing`，不得与撤回提醒混淆。
8. 保存快照时，将本次事实层、成员表和页游标一并写入下期快照，而不只写入 stable_key 集合。下期运行时先恢复事实层，再比较新记录；若下期因上期快照缺少成员表而无法判断某条记录是否重复，应标为 `partial`，不得默认其为 new。
