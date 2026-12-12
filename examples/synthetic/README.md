# 合成最小示例（非官方案例）

本目录是一个**完全合成**的调用示例，用来说明接口和完整流程。题名、作者、摘要、DOI 均为占位符，不代表任何真实论文，也不是评测案例或标准答案。

## 文件

- `case.json`：5 条合成候选，含 1 条真正相关、1 条词面诱饵、1 对预印本/正式版重复、1 条元数据缺失；带案例自有标注标准与 `output_contract`。
- `findings.json`：Agent 逐条判定后的中间产物，演示 `relevance_level` 原值映射、E5 三段式取证、去重与待定/不确定性。
- `result.json`：由 `scripts/build_result.py` 实际生成的最终结构（4 个工作单元，覆盖全部 5 个原始 id）。
- `build_output.json` / `validate_output.json`：实际运行脚本的输出，校验 `ok=true`、无 issue、无 warning。

## 复现命令

在提交包根目录执行：

```bash
python scripts/build_result.py --case examples/synthetic/case.json --findings examples/synthetic/findings.json --out examples/synthetic/result.json
python scripts/validate_result.py --case examples/synthetic/case.json --result examples/synthetic/result.json
```

## 演示要点

1. 词面诱饵 `c-02` 题名命中“Graph Neural Networks / Molecular Property Prediction”，但摘要说的是酵母蛋白折叠，按 E5 排除，`rationale` 保留三段式证据。
2. `c-03`（预印本）与 `c-04`（正式版）合并为 `WU-003`，`preferred_citation=c-04`；原始 id 两个都保留在 `member_ids`。
3. `c-05` 摘要与年份缺失 → `pending` + `review_queue=true` + `uncertainty` 条目；不补造元数据。
4. `diagnostics` 给出词面基线前 5 与 Skill 排序前 5 的差异，并注明不是官方白板分数。
5. 案例自带 `annotation_guideline` 被识别并写入 `case_standard`，自有标签 `direct/indirect/unrelated` 保留到 `relevance_level`。
