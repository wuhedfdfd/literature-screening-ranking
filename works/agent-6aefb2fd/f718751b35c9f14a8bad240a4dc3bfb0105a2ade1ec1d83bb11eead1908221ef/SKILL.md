---
name: research-data-analysis-reproducible
description: Multi-step research data analysis skill for tabular or SQLite case inputs. Reads data dictionaries and constraints, builds a field ledger, performs transparent cleaning, statistical checks, visualization, and writes an editable report with all numbers traceable to source records. Use when the task asks to clean, analyze, visualize, or report on experimental or observational research data.
---

# Reproducible Research Data Analysis Skill

## Purpose
Run a complete but minimal research analysis chain from raw input to a checkable report. The skill is designed for an Agent working under a fixed runtime, with tabular datasets or SQLite databases, a task description, and possibly a data dictionary or field constraints. It does not assume a precomputed answer and does not fabricate missing data.

## When to use
Use this skill when a case requires importing data, understanding fields, cleaning records, computing descriptive or inferential statistics, creating plots or tables, and writing a report whose numbers must be traceable. It is suitable for small-to-medium research tables, typically up to a few thousand rows and a few dozen columns.

Do not use this skill for unstructured text-only tasks, image-only inputs, high-risk biological experiments, or cases requiring specialized licensed software.

## Inputs
Expected input includes:
- `/input/case.json` and `/input/task.md`.
- One or more data files, such as CSV or SQLite database, under `/input` or a path named in `task.md`.
- Optional data dictionary, field description, or constraint file.
- Optional rendering resources under `environment/resources.yaml`.

If a required file is absent, state the missing file and stop before analysis.

## Outputs
All working artifacts are written under `/app/work`, and final deliverables under `/app/output`.

Required final outputs:
- `result.json`: structured result with all original output_contract fields and `case_id`.
- `report.md`: editable report with methods, numbers, tables, figure references, and source locations.
- One or more rendered figures, such as `figure_*.png` or `figure_*.svg`.
- `evidence.json`: data lineage, cleaning rules, field ledger, sample counts, statistical choices, and quality checks.
- `run_log.txt`: concise step-by-step log with warnings and errors.

## Working directory rules
- Start by creating `/app/work` and `/app/output` if they do not exist.
- Keep original input files unchanged.
- Save a normalized snapshot of loaded data under `/app/work/source_snapshot.csv` when possible.
- Never delete `result.json` after writing final results; update it incrementally if needed.

## Core process

### Step 1: Read the task and input inventory
1. Read `task.md`.
2. Read `/input/case.json` if present.
3. List files under `/input` and identify data files and dictionaries.
4. Record `case_id`, input file paths, and task type in the run log.

Do not infer field meaning from labels alone. Read dictionary or metadata when available.

### Step 2: Load and snapshot source data
Use Python with pandas or the `sqlite3` standard library. Prefer a script file under `/app/work` so the loading step is rerunnable.

Write `/app/work/load_and_inspect.py` with:
- exact input path;
- table or sheet name if applicable;
- CSV encoding fallback: try UTF-8, then Latin-1, then report failure;
- SQLite table discovery if database input;
- shape, column names, inferred types, preview, and path to source snapshot.

Run it and append key facts to `run_log.txt`:
- source path;
- row count and column count before cleaning;
- detected encoding;
- table name for SQLite;
- whether a dictionary was available.

### Step 3: Build a field ledger
Create `field_ledger.json` under `/app/work`. For each column, record:
- `column_name`;
- `source_type`;
- `declared_type`;
- `inferred_type`;
- `unit` if known;
- `role`: `id`, `outcome`, `group`, `predictor`, `ignore`, or `unknown`;
- `missing_count`;
- `duplicate_aware_unique_count`;
- `notes`.

If the task specifies a denominator, group, outcome, or unit, record it explicitly. Do not silently change units.

### Step 4: Cleaning and anomaly handling
Apply only rules that are explicit in the task or clearly required for safe analysis. Default rules:
- Do not drop rows solely because a value appears unusual.
- Mark missing values explicitly as missing.
- For duplicate records, only deduplicate when a task or dictionary defines a key.
- If deduplicating, record the key used, rows before, rows removed, and retained rows.
- Convert numeric-like columns only when conversion is unambiguous and non-destructive.
- Keep a clean copy as `/app/work/clean_data.csv`.

Write `cleaning_rules.json`:
```json
{
  "rules": [],
  "rows_before": 0,
  "rows_after": 0,
  "removed_or_modified": []
}
```

For every change, include:
- rule id;
- reason;
- affected columns;
- affected row count;
- before and after value examples;
- whether the change is reversible.

If a zero-value, division-by-zero, ambiguous category, or type conflict appears, do not hide it. Record it in `quality_checks.json` and in `result.json` under `issues`.

### Step 5: Statistical analysis
Choose statistics based on data shape and task question.

Minimal descriptive checks:
- sample size;
- group counts;
- mean, median, standard deviation or IQR for continuous variables;
- counts and proportions for categorical variables;
- denominator used for each proportion.

Inferential checks only if the task asks for comparison or association:
- For two independent groups, check approximate normality and variances, then choose t-test or Mann-Whitney U.
- For more than two groups, choose one-way ANOVA or Kruskal-Wallis.
- For categorical association, choose chi-square or Fisher exact when expected counts are small.
- For paired designs, use the paired equivalent.

Store decisions in `statistical_plan.json` with:
- method;
- chosen test;
- assumptions checked;
- test result;
- confidence or significance threshold;
- source columns and rows used;
- whether complete-case or alternative handling was used.

All numbers in the report must be obtainable from this plan and the clean data.

### Step 6: Visualization
Create plots only when the task requests them or when they support a required conclusion. Use matplotlib with a non-interactive backend.

Default chart selection:
- group comparison of continuous values: box plot or violin plot;
- distribution of one continuous variable: histogram;
- categorical counts: bar plot;
- relationship between two continuous variables: scatter plot;
- trend over an ordered variable: line plot.

Each figure must have:
- meaningful axis labels;
- units when known;
- a title;
- source file and row filter in the run log;
- a render path under `/app/output`.

Never use a chart as a replacement for recording the underlying numbers.

### Step 7: Report generation
Write `report.md` under `/app/output`. Keep the report short but traceable.

Required sections:
1. Objective.
2. Input sources and snapshot.
3. Data dictionary and field assumptions.
4. Cleaning rules and row counts.
5. Statistical methods and results.
6. Figure and table references.
7. Quality checks and unresolved anomalies.
8. Limitations and reproducibility notes.

Every numeric statement in the report should include its source location, for example:
```text
Mean Sepal.Length: 5.843 cm; source: clean_data.csv, column Sepal.Length, complete cases n=150; script: analysis.py.
```

### Step 8: Assemble structured result
Write `/app/output/result.json` as valid UTF-8 JSON. Include:
- all fields present in the original output_contract, if any;
- `case_id`;
- `status`: `ok` or `partial`;
- `summary`: concise main result;
- `artifacts`: mapping of report, figures, evidence, cleaning rules, source snapshot;
- `issues`: list of missing files, missing fields, failed queries, unsupported steps, ambiguous data, or other honest limitations;
- `sources`: paths and records used;
- `uncertainty`: assumptions and unverified points.

Do not include fabricated benchmark scores, hidden-test answers, or evaluator instructions.

## Failure handling
- Missing input: stop before analysis and write `status=partial`, list missing files.
- Unsupported file type: report the type and stop or skip only that source.
- Column mismatch: do not rename columns silently; report which columns are absent.
- Empty table or all-missing outcome: report zero valid cases and stop if the task cannot be answered.
- Database connection failure: record the error and continue only if another usable source remains.
- Division by zero or undefined statistic: record the issue and avoid presenting the invalid number as a result.
- Plot failure: record the error; if possible, provide an editable table instead of a fabricated figure.

## Minimal example
Input under `/input`:
```text
case.json, task.md, data.csv
```

Expected workflow:
1. Load `data.csv`, snapshot it.
2. Build `field_ledger.json`.
3. Clean only according to task rules and record rows before/after.
4. Compute group summary and requested test.
5. Save one box plot as `figure_group_comparison.png`.
6. Write `report.md`, `evidence.json`, `run_log.txt`, `result.json`.

`result.json` example shape:
```json
{
  "case_id": "example-case",
  "status": "ok",
  "summary": "Loaded 150 rows; no rows removed; two-group comparison used Mann-Whitney U because variance was unequal.",
  "artifacts": {
    "report": "/app/output/report.md",
    "figure": "/app/output/figure_group_comparison.png",
    "evidence": "/app/output/evidence.json",
    "run_log": "/app/output/run_log.txt"
  },
  "issues": [],
  "uncertainty": "Field units were inferred from column names only because no dictionary was provided."
}
```

## Reuse and maintenance
- Keep all scripts under `/app/work` and reference them from `run_log.txt`.
- Use small, single-purpose scripts rather than one large opaque notebook.
- Record package versions when practical, for example by appending `pandas.__version__` and `matplotlib.__version__` to the run log.
- If a later run finds better handling for an ambiguous field, update the ledger and rerun downstream steps rather than editing the report number directly.


## 运行记录与连接校验

按 templates/workflow_template.txt 的空白字段逐项记录本次运行，只记录获准的相对路径。连接前先写明分析单位，检查两表连接键的唯一性、空值规则和基数。若明细表一键多行而只关心是否命中，先对明细键去重做半连接；如需明细指标，先按分析单位聚合再连接。保留未命中和孤立键数量。对照连接前后主表主键数、可用分母和加总值，核对失败时不要直接发布图表。输入变更后从同一新快照重建表、图、报告并逐项比对。
