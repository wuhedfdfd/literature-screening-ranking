# SUBMISSION

## 好任务

论文复现的最大痛点不是“跑一下代码”，而是结果对不上时说不清为什么。本题要求把材料定位、环境、参数来源、容差比较和差异归因串成可复核闭环。本作品聚焦“参数/代码/指标验算与差异归因”，针对一个真实可判定子问题：把论文声明、代码默认值、实际运行输出放在同一张带容差与原文定位的表里。其价值在于缺失不静默跳过、容差不事后调整、结论可被他人按记录独立复算。

## 好作品

Skill 名 `repro-method-verify`。输入为 `/input/case.json`、`/input/task.md` 及随附材料；主流程七步：读环境与输入→材料定位表→表头/脚注/单位/歧义闸门→参数复原（paper_explicit/code_inferred/self_set/missing 四分类）→实际运行（记命令、退出码、种子）→运行前声明容差并比较→归因与分级结论。输出 `/app/output/result.json`，含 case_id、status、repro_level、env_snapshot、materials、ambiguities、params、run_log、metrics_compare、tolerance_declared、attribution、artifacts、uncertainty、change_log，并逐字段呼应 output_contract。适用条件：案例提供可读文本/PDF 与候选实现；不适用高风险内容。失败处理表覆盖材料缺失、依赖冲突、算力不足、评价脚本缺失、结果对不上等情形，统一降级并在 uncertainty 标注人工接管点。

## 好效果

**未做平台正式对照测试，无正式分数，以下不作效果证明。** 相对不加载 Skill 的基础 Agent，本设计在机制上强制三件事：结论须带具体定位；参数须标来源等级；容差须在运行前声明。这三项对应本题“找得齐/对得上/讲得清”。是否实际优于基础 Agent，需平台在固定 3 案例、每条件 3 次重复下运行后判定；本作品不预置案例答案，不宣称增益数值。
