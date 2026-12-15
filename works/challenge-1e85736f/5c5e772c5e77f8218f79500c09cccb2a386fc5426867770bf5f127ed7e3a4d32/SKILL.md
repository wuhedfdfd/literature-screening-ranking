---
name: weekly-literature-tracker
description: 面向“最新文献发现与追踪”的可复核增量追踪 Skill。以固定时间窗、稳定去重键与快照水位，产出相对上一次快照的新增/更新/撤回清单，并给出可回放的证据。适用于订阅式定期检索、增量识别、去重合并、提醒抑制与失败重试，不用于全文阅读、自动综述或未经授权的定时抓取。
---

# 最新文献发现与追踪 Skill

## 1. 用途与边界

本 Skill 把“主题检索”升级为“可复算的追踪链路”：配置订阅 → 按固定窗口检索 → 与上一次快照比对 → 产出新增/更新/撤回清单 → 按抑制规则提醒 → 记录证据。

不做的事：不读全文、不写综述、不做科学结论判定、不进行未授权抓取、不编造元数据。缺失就写缺失。

## 2. 调用方式

Agent 在收到 /input/case.json 与 task.md 后：

1. 读取真实输入文件，不依据文件名或标签假设内容。
2. 从 case.json 抽取：订阅主题、来源集合、窗口起止与时区、上期快照路径（若有）、相关性判据。
3. 在工作目录按 §5 逐项建表、合并、比对，保留原记录行号与输入快照。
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
- counts{raw,kept,new,updated,retracted,excluded,duplicates}
- uncertainty[], change_log[]

每条候选文献必须携带：dedup_key、primary_source、provenance(sources+原生 id)、relevance_basis、window_check。

## 5. 增量判定与快照更新

在工作区为每个来源建表，每行保留来源、原始 ID、原始日期、记录位置和下列判定。输入快照只读。

1. 归一化：标题小写、去标点与多余空白、Unicode NFKC。
2. 去重键优先级：DOI（10.\d{4,9}/\S+ 归一）> arXiv id（去除版本后缀 vN）> 归一化标题+首作者姓+年份。
3. 将本窗与上期的显式 DOI、arXiv 和版本关联并为别名表。两种编号共现时保留两者。标题弱键仅在三个组成项完整且无强标识冲突时使用。不同 DOI 不凭标题合并。疑似冲突待核查。
4. 将起止时刻和事件时间统一成 UTC，以 [start,end) 筛选。分别记录发表、更新与索引时间。仅入库时间在窗内的旧文献标为延迟收录，单列补抓依据。逐条记录相关性判据命中与排除理由。
5. 对同一键按事件时间、明确版本、来源优先级和原始 ID 选最新可信记录。保留各成员与来源映射。用上期别名回查旧状态，依次判定新撤回、更正或版本变化（含预印本转正式版）、新增、未变，互斥记账。已撤回且未变的条目不再提醒。来源内发现的旧版不得覆盖新版。
6. 先按事件时间降序，再按命中数降序、来源优先级与稳定键排序。用订阅 ID、稳定键、事件类别和版本或事件时间构造提醒键。查历史提醒键阻止重复通知，再应用 suppress_window。新撤回单独列为高优先级，空窗 notices 为空。仅输出提醒建议，不发送。
7. 分来源保存成功水位与下窗快照，包括旧键、别名、事件、状态和提醒记录。仅在该来源所有分页成功后推进到 end。失败时保留旧水位与已处理页，重试从上个成功游标开始，重叠页按原始 ID 和版本去重。
8. 原始行先分为排除行和符合条件行，后者每组保留一条，其余计入 duplicates。保留行再分为新增、更新、撤回与未变。输出前核对两层计数，未变项按契约写入证据或工作记录。

## 6. 具体示例（示例，非正式结果）

输入（节选，示意）：

```json
{"case_id":"demo","topic":"graph neural network for materials",
 "window":{"start":"2024-01-01T00:00:00Z","end":"2024-02-01T00:00:00Z","tz":"UTC"},
 "snapshot_prev":"snap.json",
 "records":[{"title":"A GNN Method","doi":"10.1234/abc","source":"crossref","published":"2024-01-10","version":"1"},
            {"title":"A GNN Method","doi":"10.1234/ABC","source":"arxiv","published":"2024-01-10","version":"2"}]}
```

假设上期快照为空，两条记录都符合主题，来源优先级相同。先归一 DOI，再选版本较高的记录。

示意输出（节选，示意）：

```json
{"case_id":"demo","status":"ok","counts":{"raw":2,"kept":1,"new":1,"updated":0,"retracted":0,"excluded":0,"duplicates":1},
 "new_items":[{"dedup_key":"doi:10.1234/abc","primary_source":"arxiv","window_check":"in"}],
 "duplicate_groups":[{"dedup_key":"doi:10.1234/abc","members":["crossref:10.1234/abc","arxiv:10.1234/abc"],"merged_version":"2"}],
 "evidence":{"dedup_key_rule":"doi>arxiv>title+author+year","window_rule":"[start,end) by tz","sort_rule":"recency>relevance>source_rank>key"}}
```

该输出仅为接口与流程示意，不冒充任何正式案例结果。

## 7. 异常处理

- 日期缺失：不猜测，归入 excluded.metadata_missing 并记 uncertainty。
- 时区错位：以 window.tz 解释 naive 时间；若记录显式带偏移，先转 UTC 再判定。
- 完整查询无返回时 status=ok，counts 全零，notices 为空。若有返回但均被排除，保留真实 raw 与 excluded。
- 已指定的上期快照缺失或损坏时标 partial，保留本窗候选并暂停增量提醒和水位推进。
- 来源限流/超时/改版：该来源标记 failed，其余来源照常产出，status=partial。
- 撤稿与更正：status 含 retract/correction 时单独归入 retracted 或 updated，不混入 new。

## 8. 自查清单

- 上期快照键数量与 baseline.key_count 一致。
- 窗口 [start,end) 连续：前窗 end 等于本窗 start。
- 每条候选都有 dedup_key、provenance、window_check。
- raw = excluded + duplicates + kept，kept = new + updated + retracted + 未变数，按互斥分类复算。
- 同输入同快照重跑，核对各键分类、排序与提醒键是否一致。
- 所有不确定项写入 uncertainty，无编造来源。
