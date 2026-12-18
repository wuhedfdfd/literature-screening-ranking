# SUBMISSION

## 好任务
科研公式阅读中，公式结构容易被压平，变量定义、单位、表头脚注和推导依据常常缺失或仅凭常识猜测。本题要求对固定科研材料完成解析、推理并回到原文证据，是真实且高频的学术阅读问题。

## 好作品
本次 Skill 名为 formula-evidence-reader。输入 /input/case.json 与 task.md，优先读取实际 PDF、artifacts/publisher-source.xml 与 artifacts/source-formulas.xml。流程先识别 task 和 output_contract，再从 XML 还原 MathML 结构并保留 source-id；PDF 负责页码、段落、图表、表头脚注定位；每个公式、变量、表值、推导步骤形成证据表；最后输出 /app/output/result.json，包含原始 output_contract 字段、case_id、status、sources、uncertainty、change_log。对缺失、冲突、XML 失败标 partial 或 insufficient_evidence，不把未知填 0。

## 好效果
本次尚未运行正式评测，不报告分数或正式增益。设计针对历史薄弱项：单位、分母、冲突、来源。相比只有泛化 LaTeX 的做法，本 Skill 强制每步回到原文或 source-id，可核验性更强；实际效果以平台对照为准。