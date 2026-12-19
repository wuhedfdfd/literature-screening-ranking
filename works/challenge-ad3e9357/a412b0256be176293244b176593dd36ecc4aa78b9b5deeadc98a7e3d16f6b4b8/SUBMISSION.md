# 提交说明

## 好任务
真实查新与研发情报的核心不是找到文献，而是每条结论可回官方登记或原始文件复核。号码混用、同族越界、状态来自转载页、分母随意估计，会直接导致错误研发判断。本题要求保留筛选依据，值得做。

## 好作品
SKILL.md 以来源范围与事实边界、截止日期、号码规范化、分型检索式、候选绑定、去重同族版本、状态核验、授权分级、排序反例、可证分母、异常遗漏、result.json 为最小闭环。读取 /input/case.json、task.md 与 environment/resources.yaml；输出 /app/output/result.json，只使用已授权来源，未知状态写 unknown。

## 好效果
未在平台固定 3 案例上正式运行，无正式分数或隐藏评语，不做效果断言。可检验点：每条候选可溯源到文件、页或条目；同族有 simple 或 extended 与 basis；转载状态标 needs_official_check；分母无 evidence_locator 时 coverage 为 null。需平台同批对照验证。