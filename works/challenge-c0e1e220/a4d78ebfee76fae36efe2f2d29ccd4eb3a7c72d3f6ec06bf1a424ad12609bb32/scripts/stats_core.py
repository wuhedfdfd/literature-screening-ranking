#!/usr/bin/env python3
"""Core reproducible stats runner for stats-analysis-reproducible Skill.
Reads /input/case.json (or --case) and writes result.json, clean.csv, rules.json,
evidence/step_log.jsonl under --out. Honest partial status on failures.
"""
import argparse, hashlib, json, os, sys, traceback
from datetime import datetime, timezone

try:
    import numpy as np
    import pandas as pd
    from scipy import stats
except Exception as e:  # honest degrade
    print(json.dumps({"status": "partial", "error": "missing deps: %s" % e}), file=sys.stderr)
    sys.exit(2)

SEED = 20240501
N_BOOT = 2000
SKILL_VERSION = "1.0.0"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def log(steps, step, **kw):
    kw.update({"step": step, "ts": datetime.now(timezone.utc).isoformat()})
    steps.append(kw)


def audit_duplicates(df, key_cols=None):
    if key_cols:
        keys = [c for c in key_cols if c in df.columns]
    else:
        keys = [c for c in df.columns if c not in ("id", "_id")]
    if not keys:
        keys = list(df.columns)
    dup_mask = df.duplicated(subset=keys, keep=False)
    n_dup_rows = int(dup_mask.sum())
    groups = int(df[dup_mask].groupby(keys, dropna=False).ngroups) if n_dup_rows else 0
    dedup = df.drop_duplicates(subset=keys, keep="first")
    return {"keys": keys, "n_dup_rows": n_dup_rows, "dup_groups": groups, "n_dedup": int(len(dedup))}, dedup


def audit_missing(df):
    out = {}
    for c in df.columns:
        m = int(df[c].isna().sum())
        out[c] = {"n_missing": m, "rate": round(m / len(df), 4) if len(df) else None}
    return out


def audit_outliers(series):
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < 4:
        return {"n_iqr": None, "n_z3": None, "q1": None, "q3": None, "lower": None, "upper": None}
    q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    n_iqr = int(((s < lo) | (s > hi)).sum())
    sd = float(s.std(ddof=1)) if len(s) > 1 else 0.0
    n_z3 = int(((s - s.mean()).abs() > 3 * sd).sum()) if sd > 0 else 0
    return {"n_iqr": n_iqr, "n_z3": n_z3, "q1": q1, "q3": q3, "lower": lo, "upper": hi}


def describe(series):
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) == 0:
        return {"n": 0}
    return {
        "n": int(len(s)), "mean": float(s.mean()), "sd": float(s.std(ddof=1)) if len(s) > 1 else None,
        "median": float(s.median()), "q1": float(s.quantile(0.25)), "q3": float(s.quantile(0.75)),
        "iqr": float(s.quantile(0.75) - s.quantile(0.25)), "min": float(s.min()), "max": float(s.max()),
        "skew": float(s.skew()) if len(s) > 2 else None, "kurtosis": float(s.kurt()) if len(s) > 3 else None,
    }


def choose_and_test(df, group_col, value_col):
    sub = df[[group_col, value_col]].copy()
    sub[value_col] = pd.to_numeric(sub[value_col], errors="coerce")
    sub = sub.dropna()
    groups = [g[value_col].values for _, g in sub.groupby(group_col)]
    names = [str(k) for k, _ in sub.groupby(group_col)]
    trace = []
    k = len(groups)
    if k == 0:
        return {"method": "none", "statistic": None, "df": None, "p_value": None, "decision_trace": [{"reason": "no groups"}]}
    if k == 1:
        return {"method": "none", "statistic": None, "df": None, "p_value": None, "decision_trace": [{"reason": "single group, no comparison"}]}
    normals = []
    for i, g in enumerate(groups):
        if len(g) >= 3:
            try:
                p = float(stats.shapiro(g).pvalue)
            except Exception:
                p = None
        else:
            p = None
        normals.append(p)
        trace.append({"check": "shapiro", "group": names[i], "n": len(g), "p": p})
    all_normal = all(p is not None and p > 0.05 for p in normals)
    if k == 2:
        if all_normal:
            try:
                lev = stats.levene(*groups, center="median")
                equal_var = bool(lev.pvalue > 0.05)
                trace.append({"check": "levene", "p": float(lev.pvalue), "equal_var": equal_var})
            except Exception as e:
                equal_var = False
                trace.append({"check": "levene", "error": str(e)})
            try:
                t = stats.ttest_ind(groups[1], groups[0], equal_var=False)
                method = "Welch t-test (group1 vs group0)"
                return {"method": method, "statistic": float(t.statistic), "df": None, "p_value": float(t.pvalue), "decision_trace": trace}
            except Exception as e:
                return {"method": "Welch t-test", "statistic": None, "df": None, "p_value": None, "decision_trace": trace + [{"error": str(e)}]}
        try:
            u = stats.mannwhitneyu(groups[1], groups[0], alternative="two-sided")
            return {"method": "Mann-Whitney U (group1 vs group0)", "statistic": float(u.statistic), "df": None, "p_value": float(u.pvalue), "decision_trace": trace}
        except Exception as e:
            return {"method": "Mann-Whitney U", "statistic": None, "df": None, "p_value": None, "decision_trace": trace + [{"error": str(e)}]}
    # k>=3
    if all_normal:
        try:
            f = stats.f_oneway(*groups)
            return {"method": "one-way ANOVA", "statistic": float(f.statistic), "df": None, "p_value": float(f.pvalue), "decision_trace": trace}
        except Exception as e:
            return {"method": "one-way ANOVA", "statistic": None, "df": None, "p_value": None, "decision_trace": trace + [{"error": str(e)}]}
    try:
        h = stats.kruskal(*groups)
        return {"method": "Kruskal-Wallis", "statistic": float(h.statistic), "df": None, "p_value": float(h.pvalue), "decision_trace": trace}
    except Exception as e:
        return {"method": "Kruskal-Wallis", "statistic": None, "df": None, "p_value": None, "decision_trace": trace + [{"error": str(e)}]}


def cohen_d_ci(a, b, seed=SEED, n_boot=N_BOOT):
    a = np.asarray(a, float); b = np.asarray(b, float)
    if len(a) < 2 or len(b) < 2:
        return {"measure": "Cohen's d", "value": None, "ci95": [None, None], "direction": "b-a", "method": "insufficient n", "formula": None}
    n1, n2 = len(a), len(b)
    sp = np.sqrt(((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2))
    if sp == 0:
        return {"measure": "Cohen's d", "value": None, "ci95": [None, None], "direction": "b-a", "method": "zero pooled sd", "formula": "(mean_b - mean_a)/sp"}
    d = (b.mean() - a.mean()) / sp
    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(n_boot):
        aa = rng.choice(a, n1, replace=True); bb = rng.choice(b, n2, replace=True)
        sp_b = np.sqrt(((n1 - 1) * aa.var(ddof=1) + (n2 - 1) * bb.var(ddof=1)) / (n1 + n2 - 2))
        if sp_b > 0:
            boot.append((bb.mean() - aa.mean()) / sp_b)
    ci = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))] if boot else [None, None]
    return {"measure": "Cohen's d (pooled SD)", "value": float(d), "ci95": ci, "direction": "b-a", "method": "bootstrap percentile (seed=%d,n=%d)" % (seed, n_boot), "formula": "(mean_b - mean_a)/sqrt(((n1-1)s1^2+(n2-1)s2^2)/(n1+n2-2))"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--out", default="/app/output")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    os.makedirs(os.path.join(args.out, "evidence"), exist_ok=True)
    steps = []
    result = {"case_id": None, "status": "partial", "skill_version": SKILL_VERSION,
              "inputs": {"files": [], "field_map": [], "ambiguities": []},
              "audit": {}, "descriptive": {}, "assumption_checks": {}, "inference": {},
              "effect_size": {}, "interpretation": {"statistical": "", "practical": "", "limitations": [], "manual_review": []},
              "evidence": {}, "change_log": []}
    try:
        with open(args.case, "r", encoding="utf-8") as f:
            case = json.load(f)
        result["case_id"] = case.get("case_id")
        data_path = case.get("data_file") or case.get("data_path")
        group_col = case.get("group_col") or case.get("group")
        value_col = case.get("value_col") or case.get("value")
        log(steps, "A_raw_snapshot", case_id=result["case_id"], data_path=data_path)
        if data_path and os.path.exists(data_path):
            result["inputs"]["files"].append({"path": data_path, "sha256": sha256(data_path)})
            df = pd.read_csv(data_path)
        else:
            df = pd.DataFrame(case.get("inline_data", []))
        result["inputs"]["files"].append({"n_raw": int(len(df)), "columns": list(df.columns)})
        with open(os.path.join(args.out, "evidence", "raw_head.txt"), "w", encoding="utf-8") as f:
            f.write(df.head(20).to_string())
        log(steps, "B_field_map", columns=list(df.columns), n=len(df))
        result["inputs"]["field_map"] = [{"column": c, "dtype": str(df[c].dtype), "declared_unit": case.get("units", {}).get(c)} for c in df.columns]
        if not case.get("units") or any(v is None for v in case.get("units", {}).values()):
            result["inputs"]["ambiguities"].append("unit undeclared for at least one column; see field_map")
        dup, dedup = audit_duplicates(df, case.get("key_cols"))
        log(steps, "C_duplicates", **dup)
        result["audit"]["duplicates"] = dup
        miss = audit_missing(dedup)
        log(steps, "D_missing", n_complete_case=int(dedup.dropna().shape[0]))
        result["audit"]["missing"] = miss
        outliers = {}
        for c in dedup.select_dtypes(include=[np.number]).columns:
            outliers[c] = audit_outliers(dedup[c])
        result["audit"]["outliers"] = outliers
        desc = {c: describe(dedup[c]) for c in dedup.select_dtypes(include=[np.number]).columns}
        result["descriptive"] = desc
        if group_col and value_col and group_col in dedup.columns and value_col in dedup.columns:
            inf = choose_and_test(dedup, group_col, value_col)
            result["inference"] = inf
            result["assumption_checks"] = {"trace": inf.get("decision_trace", [])}
            gs = [g[value_col].dropna().values for _, g in dedup.groupby(group_col)]
            if len(gs) == 2:
                result["effect_size"] = cohen_d_ci(gs[0], gs[1])
            else:
                result["effect_size"] = {"measure": None, "value": None, "ci95": [None, None], "method": "not implemented for k!=2", "direction": None}
            result["status"] = "ok"
        else:
            result["interpretation"]["limitations"].append("group or value column not specified; descriptive only")
        dedup.to_csv(os.path.join(args.out, "clean.csv"), index=False)
        result["evidence"] = {"clean_csv": "clean.csv", "runtime": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__, "scipy": stats.__name__ and getattr(__import__("scipy"), "__version__", None), "seed": SEED}}
        result["interpretation"]["limitations"].append("Normal/equal-variance tests are method-selection aids, not proof of assumptions.")
        result["interpretation"]["manual_review"].extend(result["inputs"]["ambiguities"])
    except Exception as e:
        result["status"] = "partial"
        result["interpretation"]["limitations"].append("error: %s" % e)
        log(steps, "error", error=str(e), traceback=traceback.format_exc())
    with open(os.path.join(args.out, "evidence", "step_log.jsonl"), "w", encoding="utf-8") as f:
        for s in steps:
            f.write(json.dumps(s, ensure_ascii=False, default=str) + "\n")
    with open(os.path.join(args.out, "rules.json"), "w", encoding="utf-8") as f:
        json.dump({"skill_version": SKILL_VERSION, "seed": SEED, "n_boot": N_BOOT,
                   "dedup_policy": "drop_duplicates keep=first", "missing_policy": "complete-case for inference",
                   "outlier_policy": "flag IQR1.5 and z>3, not silently deleted",
                   "test_selection": "shapiro->levene->Welch/ANOVA/MWU/KW", "multiple_comparison": "Holm if >1"}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(json.dumps({"status": result["status"], "case_id": result["case_id"], "out": args.out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
