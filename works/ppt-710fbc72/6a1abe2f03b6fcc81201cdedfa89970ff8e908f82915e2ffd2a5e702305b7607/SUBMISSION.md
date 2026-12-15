## 好任务
学术汇报常被做成“像 PPT 但进不了真实流程”的产物：母版没继承、文本框溢出后压字号、图表被拉伸、图号与正文错位、只修封面。本题要求把论文与指定模板真正适配，并保留页级证据与可复跑记录，这正是科研排版要解决的痛点。

## 好作品
Skill 名 academic-slide-adapt。输入 /input/case.json 与 task.md，读取真实论文、图表与模板，输出可编辑 deck.pptx、导出 deck.pdf 与 preview PNG，以及 result.json（含 main_claims、slide_plan、evidence_map、template_trace、render_check、font_report、change_log、uncertainty、artifacts）。
关键流程：抽取带定位的主张 → 按页数分配页类型 → 用 python-pptx 写入模板版式并核验继承 → 以固定字号阶梯和版心约束避免溢出 → 图表等比缩放并统一图号引用 → 页脚页码跨页一致 → LibreOffice 导出 PDF 后逐页渲染 PNG → 逐页自检写回 result.json。
适用：有模板或无模板、不同页数、不同字体环境。失败处理：模板缺版式、字体回退、图表源失效、导出失败均分别记录，状态可为 partial。

## 好效果
未在正式平台提交前做过完整官方案例对照，因此此处不声明正式分数。可验证的对照建议：相同输入与模板下，基础 Agent 无 Skill 时按同一任务描述运行；比较 (a) 母版/版式继承页数占比、(b) 溢出页数、(c) 图号引用一致率、(d) 导出页数与 pptx 页数一致率、(e) 他人按记录复跑的成功率。上述为可复跑的对照方法，尚未在平台案例上执行得到结论。
