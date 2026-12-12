#!/usr/bin/env python3
"""Build /app/output/result.json from /input/case.json and /app/work/findings.json.

Stdlib only. The script never invents scientific metadata: it discovers the
candidate list, enforces full id coverage, derives documented ranking fields,
mirrors the output contract, and computes an honest title-keyword baseline.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone

CANDIDATE_KEYS = ("candidates", "papers", "records", "items", "search_results", "documents", "literature")
ID_KEYS = ("id", "candidate_id", "paper_id", "doc_id", "uid", "key", "pmid")
SCORE_KEYS = ("research_question_fit", "population_fit", "method_fit", "evidence_fit", "time_fit")
CASE_ID_KEYS = ("case_id", "id", "challenge_id", "caseId", "task_id")
STANDARD_KEYS = (
    "annotation_guideline", "relevance_criteria", "label_definitions",
    "inclusion_criteria", "exclusion_criteria", "rubric", "grading",
    "evaluation", "标注标准", "相关性标准", "纳入标准", "排除标准",
)


def now():
    return datetime.now(timezone.utc).isoformat()


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def find_candidates(case):
    """Return (json_path, list). Searches top level then one nesting level."""
    scopes = [("$", case)]
    for key, value in case.items():
        if isinstance(value, dict):
            scopes.append(("$." + key, value))

    for prefix, scope in scopes:
        for key in CANDIDATE_KEYS:
            value = scope.get(key)
            if isinstance(value, list) and value and all(isinstance(x, (dict, str)) for x in value):
                return prefix + "." + key, value
    for prefix, scope in scopes:
        for key, value in scope.items():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                if any(k in value[0] for k in ID_KEYS) or "title" in value[0]:
                    return prefix + "." + key, value
    return None, []


def candidate_id(item, index):
    if isinstance(item, dict):
        for key in ID_KEYS:
            if item.get(key) not in (None, ""):
                return str(item[key])
    return "idx-%03d" % (index + 1)


def get_case_id(case, findings):
    for key in CASE_ID_KEYS:
        if case.get(key) not in (None, ""):
            return str(case[key])
    return findings.get("case_id")


def find_case_standard(case):
    hits = []
    for key in STANDARD_KEYS:
        if key in case and case[key] not in (None, "", [], {}):
            hits.append({"path": "$." + key, "value": case[key]})
    task = case.get("task") or case.get("task_md") or case.get("instructions")
    if isinstance(task, str):
        for line in task.splitlines():
            if any(k in line for k in ("标注", "相关", "纳入", "排除", "评分", "标准")):
                hits.append({"path": "$.task.md", "value": line.strip()[:400]})
                if len(hits) >= 20:
                    break
    return hits


def contract_info(case, findings):
    """Support field list, JSON Schema properties, or example object."""
    contract = None
    source = None
    for key in ("output_contract", "contract", "output_fields", "required_fields"):
        value = case.get(key)
        if isinstance(value, (list, dict)):
            contract, source = value, "$." + key
            break
    fields = []
    if isinstance(contract, list):
        fields = [str(f) for f in contract]
    elif isinstance(contract, dict):
        props = contract.get("properties")
        if isinstance(props, dict):
            fields = list(props.keys())
        elif "fields" in contract and isinstance(contract["fields"], list):
            fields = [str(f) for f in contract["fields"]]
        else:
            fields = list(contract.keys())
    mirrored, status = {}, {}
    for field in fields:
        if field in findings:
            mirrored[field] = findings[field]
            status[field] = "from_findings"
        elif field in case:
            mirrored[field] = case[field]
            status[field] = "from_case"
        else:
            mirrored[field] = None
            status[field] = "not_provided"
    return fields, mirrored, status, source


def compute_score(record):
    scores = record.get("scores") or {}
    try:
        total = 0
        for key in SCORE_KEYS:
            value = int(scores.get(key, 0) or 0)
            total += (2 if key in ("research_question_fit", "method_fit") else 1) * value
        total -= 2 * int(scores.get("conflict_flag", 0) or 0)
        return total
    except (TypeError, ValueError):
        return 0


def decision_rank(record):
    return {"include": 0, "pending": 1, "exclude": 2}.get(record.get("decision"), 3)


def title_key(record):
    text = str(record.get("title") or "").lower()
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", text)
    return " ".join(text.split())


def year_key(record):
    try:
        return -int(record.get("year"))
    except (TypeError, ValueError):
        return 0


def query_terms(case, findings):
    terms = set()
    for key in ("research_question", "query", "question", "topic"):
        value = case.get(key)
        if isinstance(value, str):
            for token in re.findall(r"[A-Za-z]{4,}|[\u4e00-\u9fff]{2,}", value.lower()):
                terms.add(token)
    for value in findings.get("query_terms", []) or []:
        if isinstance(value, str) and value.strip():
            terms.add(value.strip().lower())
    return sorted(terms)


def sort_records(records):
    return sorted(records, key=lambda r: (
        decision_rank(r),
        -int(r.get("score", 0) or 0),
        -int((r.get("scores") or {}).get("evidence_fit", 0) or 0),
        year_key(r),
        title_key(r),
        int(r.get("input_order", 999999) or 999999),
    ))


def tie_reason(current, previous, rule):
    if previous is None:
        return "首位，无需平局判定"
    reasons = {
        1: "决策层优先：%s > %s" % (current.get("decision"), previous.get("decision")),
        2: "score 较高：%s > %s" % (current.get("score"), previous.get("score")),
        3: "evidence_fit 较高",
        4: "年份较新",
        5: "规范化题名字序靠前",
        6: "原始输入顺序靠前",
    }
    return reasons.get(rule, "按既定平局规则")


def build_baseline(records, terms, top_n=5):
    def hits(record):
        title = title_key(record)
        return sum(1 for term in terms if term and term in title)

    for record in records:
        record.setdefault("baseline_title_hits", hits(record))

    baseline_sorted = sorted(
        records,
        key=lambda r: (-int(r.get("baseline_title_hits", 0) or 0), int(r.get("input_order", 999999) or 999999)),
    )
    skill_sorted = sort_records(records)
    baseline_top = [r["work_unit_id"] for r in baseline_sorted[:top_n]]
    skill_top = [r["work_unit_id"] for r in skill_sorted[:top_n]]
    pos_b = {wid: i + 1 for i, wid in enumerate(baseline_top)}
    pos_s = {wid: i + 1 for i, wid in enumerate(skill_top)}
    changed = sum(1 for wid in set(pos_b) | set(pos_s) if pos_b.get(wid) != pos_s.get(wid))
    return {
        "baseline": "title_keyword_hits",
        "query_terms": terms[:20],
        "baseline_top5": baseline_top,
        "skill_top5": skill_top,
        "changed_positions": changed,
        "note": "基线为可复现的词面代理，不是官方白板分数；仅用于展示词面命中陷阱的修正。",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True)
    parser.add_argument("--findings", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    case = load_json(args.case)
    findings = load_json(args.findings)
    if not isinstance(findings, dict):
        print("findings.json must be a JSON object", file=sys.stderr)
        return 2

    candidate_path, candidates = find_candidates(case)
    original_ids = [candidate_id(item, i) for i, item in enumerate(candidates)]

    records = [r for r in findings.get("records", []) if isinstance(r, dict)]
    covered = set()
    for record in records:
        for mid in record.get("member_ids", []) or []:
            covered.add(str(mid))
        if record.get("source_id"):
            covered.add(str(record["source_id"]))

    for i, (item, oid) in enumerate(zip(candidates, original_ids)):
        if oid in covered:
            continue
        info = item if isinstance(item, dict) else {}
        records.append({
            "work_unit_id": "WU-missing-%03d" % (i + 1),
            "member_ids": [oid],
            "title": info.get("title", str(item)),
            "authors": info.get("authors"),
            "year": info.get("year"),
            "venue": info.get("venue") or info.get("journal"),
            "doi": info.get("doi"),
            "source_url": info.get("url") or info.get("source_url"),
            "fixture": False,
            "pub_status": "unknown",
            "preferred_citation": None,
            "relevance_level": None,
            "review_queue": True,
            "review_reason": "未收到该候选的逐条判定",
            "evidence_level": "metadata_only",
            "scores": {key: 0 for key in SCORE_KEYS},
            "score": 0,
            "decision": "pending",
            "evidence_role": "none",
            "priority_zone": "later",
            "rationale": "脚本补全：该候选未被逐条判定，为保证全量覆盖进入待定；需人工复核。",
            "evidence_quote": None,
            "source_locator": "%s[%d]" % (candidate_path or "unknown", i),
            "confidence": "low",
            "status": "partial",
            "uncertainty_note": "未收到该候选的判定结果",
            "input_order": i,
        })

    for i, record in enumerate(records):
        record.setdefault("input_order", i)
        if "score" not in record:
            record["score"] = compute_score(record)
        if not record.get("work_unit_id"):
            record["work_unit_id"] = "WU-%03d" % (i + 1)
        record.setdefault("decision", "pending")
        record.setdefault("rationale", "未提供逐条理由")
        record.setdefault("evidence_quote", None)
        record.setdefault("source_locator", candidate_path or "unknown")
        record.setdefault("confidence", "low")
        record.setdefault("evidence_role", "none")
        record.setdefault("evidence_level", "metadata_only")

    top_k = findings.get("top_k")
    if not isinstance(top_k, int) or top_k <= 0:
        top_k = max(1, int(len(records) * 0.2 + 0.999))
    ranked = sort_records(records)
    for pos, record in enumerate(ranked, start=1):
        record["priority_zone"] = "review_first" if pos <= top_k else "later"

    ranking = findings.get("ranking")
    if not isinstance(ranking, list) or not ranking:
        ranking = []
        previous = None
        for pos, record in enumerate(ranked, start=1):
            if previous is None:
                rule = 1
            elif record.get("decision") != previous.get("decision"):
                rule = 1
            elif record.get("score") != previous.get("score"):
                rule = 2
            elif (record.get("scores") or {}).get("evidence_fit") != (previous.get("scores") or {}).get("evidence_fit"):
                rule = 3
            elif record.get("year") != previous.get("year"):
                rule = 4
            elif title_key(record) != title_key(previous):
                rule = 5
            else:
                rule = 6
            ranking.append({
                "rank": pos,
                "work_unit_id": record["work_unit_id"],
                "decision": record.get("decision"),
                "score": record.get("score"),
                "priority_zone": record.get("priority_zone"),
                "tie_break_reason": tie_reason(record, previous, rule),
            })
            previous = record

    case_id = get_case_id(case, findings)
    fields, mirrored, contract_status, contract_source = contract_info(case, findings)
    terms = query_terms(case, findings)
    diagnostics = findings.get("diagnostics") or build_baseline(records, terms)

    counts = {}
    for record in records:
        counts[record.get("decision", "unknown")] = counts.get(record.get("decision", "unknown"), 0) + 1
        role = record.get("evidence_role")
        if role:
            counts[role] = counts.get(role, 0) + 1

    assumptions = list(findings.get("assumptions", []))
    standards = findings.get("case_standard") or find_case_standard(case)
    if not standards:
        assumptions.append("案例未提供标注标准，使用 Skill 默认口径（见 references/screening-rubric.md）")

    mirror_computed = {
        "case_id", "records", "ranking", "status", "input_summary",
        "dedup_summary", "screening_summary", "evidence_log",
        "uncertainty", "change_record", "assumptions", "ranking_rules",
        "diagnostics", "output_contract_fields", "contract_field_status",
    }

    result = {
        "case_id": case_id,
        "output_contract_fields": fields,
        "contract_field_status": contract_status,
        "contract_source": contract_source,
        "status": findings.get("status", "partial" if any(r.get("status") == "partial" for r in records) else "completed"),
        "assumptions": assumptions,
        "case_standard": standards,
        "input_summary": findings.get("input_summary", {
            "input_total": len(candidates),
            "candidate_path": candidate_path,
            "missing_field_counts": {},
            "source_paths": ["/input/case.json", "/input/task.md"],
        }),
        "dedup_summary": findings.get("dedup_summary", {
            "input_total": len(candidates),
            "work_units": len(records),
            "merged_count": sum(max(0, len(r.get("member_ids", [])) - 1) for r in records),
            "removed_duplicate_count": len(candidates) - len(records),
            "needs_review_count": sum(1 for r in records if r.get("review_queue")),
            "fixture_count": sum(1 for r in records if r.get("fixture")),
        }),
        "records": records,
        "ranking": ranking,
        "ranking_rules": findings.get("ranking_rules", "决策层 include>pending>exclude；score 降序；evidence_fit 降序；年份降序；题名字序；原始顺序。"),
        "ranking_scoring_source": findings.get("ranking_scoring_source", "skill_default"),
        "evidence_log": findings.get("evidence_log", []),
        "uncertainty": findings.get("uncertainty", []),
        "change_record": findings.get("change_record", []),
        "screening_summary": findings.get("screening_summary", counts),
        "diagnostics": diagnostics,
        "top_k": top_k,
    }
    # Mirror only fields the builder has not computed itself. Otherwise a
    # contract field named "ranking"/"records"/"status" would overwrite the
    # real computed value with a case-side placeholder or null.
    for field, value in mirrored.items():
        if field not in result:
            result[field] = value
        elif result[field] is None and value is not None:
            result[field] = value
    for field in mirror_computed:
        if field in contract_status:
            contract_status[field] = "computed_by_builder"
    result["contract_field_status"] = contract_status

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print(json.dumps({
        "out": args.out,
        "case_id": case_id,
        "input_total": len(candidates),
        "records": len(records),
        "ranking": len(ranking),
        "covered_original_ids": sum(1 for oid in original_ids if oid in covered or any(oid in (r.get("member_ids") or []) for r in records)),
        "contract_fields": fields,
        "diagnostics_baseline": diagnostics.get("baseline"),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
