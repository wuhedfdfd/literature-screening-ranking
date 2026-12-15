---
name: academic-slide-adapt
description: 将论文/材料与指定 PPT 模板适配为可编辑学术汇报。核验母版/版式继承、版心约束、字号梯度、图表等比缩放、图号引用、页脚一致与导出渲染一致性；输出 pptx、PDF/PNG 预览与 result.json 页级证据映射。
---

# academic-slide-adapt

## 用途与适用条件
把一篇论文或研究材料，在组织方给定的 PPT 模板上，生成一份可继续编辑、证据可追溯、导出渲染一致的学术汇报。
适用：有无模板均可；有模板时以真实母版/版式继承关系为准。
不适用：需要编造未在源材料中出现的数字、图表或结论；无模板时不得伪造“模板继承”。
调用方式：读取 /input/case.json 与 task.md，扫描 /input 下的论文、图表与模板文件，产出到 /app/output。

## 输入
- /input/case.json：case_id、任务说明、输出契约、模板与材料路径。
- /input/*.pdf|*.md|*.docx|*.pptx|*.png|*.jpg|*.svg：源论文、图表与模板。
- task.md：固定的受众、时长、页数、版心与不确定性规则。
读取真实文件内容；标签只作提示，不当事实依据。

## 输出契约（写入 /app/output/result.json）
```json
{
  "case_id": "string",
  "status": "ok|partial|failed",
  "main_claims": [{"slide": 1, "claim": "...", "sources": ["paper:p3", "fig:1"]}],
  "slide_plan": [{"slide": 1, "type": "title|outline|method|result|discussion|limit|ref", "title": "...", "evidence": ["论文定位"], "overflow_checked": true}],
  "evidence_map": [{"slide": 1, "text_span": "...", "source": "paper:p3/fig:1", "type": "figure|table|sentence|data"}],
  "template_trace": [{"slide": 1, "layout": "Title and Content", "placeholder": "title+body", "inherited": true}],
  "render_check": [{"slide": 1, "pptx_page": 1, "pdf_page": 1, "png": "/app/output/preview/slide-01.png", "delta": "pass|warn|fail", "note": "..."}],
  "font_report": [{"font": "Noto Sans CJK", "fallback": false, "slides": [1,2]}],
  "change_log": [{"ts": "ISO8601", "action": "...", "page": 1}],
  "uncertainty": ["..."],
  "artifacts": {"pptx": "/app/output/deck.pptx", "pdf": "/app/output/deck.pdf", "preview": "/app/output/preview/"}
}
```

## 主流程
1. 解析输入。读 case.json/task.md，列出模板、材料与图表路径；未在文件中出现的论文事实不得使用。
2. 抽取主线。形成 4–8 条主张，每条附论文定位（章节/段落/页码、图表号）。无法定位的放入 uncertainty。
3. 页结构编排。按 task.md 的页数、受众、时长分配页面类型：封面/目录/背景/方法/结果/讨论/限制/参考。每页一个主张，禁止整段粘贴。
4. 模板继承。用 python-pptx 打开模板，读取 slide_master、slide_layouts、placeholders；把内容写入最贴合的版式，保留占位符继承。占位符缺失时在新增的文本框中实现并记录替代路径（不能宣称继承）。
5. 版心与字号阶梯。以模板版心（左右上下边距）为准，标题用固定阶梯（示例：标题 32/28/24pt，正文 20/18/16pt，注释 12pt），优先减少文字再降字号；不得低于 12pt。文本框按 ".fit_text" 或手动换行避免溢出，记录是否降级。
6. 图表适配。按容器宽高比等比缩放（不超过 1.0），保持坐标轴/图例可读；统一图号（图1, 图2…），正文引用与图号一一对齐；矢量与位图混排时优先矢量。
7. 跨页一致性。页脚、页码、标题位置、留白按同一套坐标写回；批量应用后逐页比对。
8. 讲稿/备注。每页 notes 写 2–4 句讲解要点，指出该页证据定位与不确定性。
9. 导出与渲染。用 LibreOffice 无头导出 PDF，用可用的 PDF 渲染器按实际页序逐页生成 PNG。缺工具时记录受影响环节并按下文保留已有文件。
10. 自检与 result.json。对每页运行校验：模板继承是否真实、是否溢出、图号引用是否一致、导出页数是否与 pptx 页数一致、字体是否回退。结果写入 result.json 并列出 artifacts。

## 决策规则与阈值
- 材料无对应证据：放 uncertainty，不编造。
- 文本框候选压缩次序：删减文字 → 缩短标题 → 降到上一档字号 → 拆成两页。
- 字号底线：正文 ≥14pt，注释 ≥12pt；触底线仍溢出，切分页面。
- 图片缩放：等比，最大边 ≤ 容器对应边；裁切只允许去白边。
- 图号与正文引用必须同集；不一致即 fail 并回写。
- 导出页数 ≠ pptx 页数：以 pptx 为准，导出重跑一次；再失败记 fail。

## 异常与失败处理
- 模板缺版式：改用母版占位符或自建文本框架；在 template_trace 中 inherited=false 并说明。
- 字体缺失：替换为同族可用字体，记录 font_report.fallback=true；不得静默替换。
- 图表源失效：跳过该图，正文引用改为“图缺失”，进 uncertainty。
- 导出失败：status=partial；保留 pptx 与已导出预览；说明限制。
- 重复运行：仅覆盖 /app/output 下同名产物，写入 change_log。

## 最小调用示例（示例，非正式结果）
输入：/input/case.json 指向 paper.pdf 与模板 template.pptx；task.md 要求 10 页、8 分钟、中文受众。
调用：读取文件 → 抽取 6 条主张 → 写 10 页 → 运行校验 → 导出 deck.pdf 与 preview/slide-01..10.png。
示意输出：result.json 中 slide_plan 有 10 条、evidence_map 与每页正文对齐、render_check 每页 pass/warn；artifacts 指向 deck.pptx、deck.pdf、preview/。
（上述为接口示意，不是任何正式案例结果。）

## 交付验收（他人可复跑）
- /app/output/result.json 字段齐全，status 与限制一致。
- /app/output/deck.pptx 可打开、可编辑、母版/版式继承可查。
- /app/output/deck.pdf 与 preview/slide-XX.png 与 pptx 渲染一致（页数、顺序、标题）。
- evidence_map 覆盖每页每项事实，且 source 指向真实论文位置。
- render_check 每页有明确 pass/warn/fail 与说明。
- change_log 记录耗时关键动作；uncertainty 列出无法判断项。

## 逐页复核
从成品重新读取每页版式名、母版关系与占位符编号，对照模板确认继承。按页列出超出版心的元素，再看实际渲染图，逐项核对标题行数、末行截断、图号、页脚与字体回退。修改后重新导出并检查受影响页面。预览缺页时标 partial，只记录实际生成的路径。
