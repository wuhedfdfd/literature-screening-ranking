#!/usr/bin/env python3
"""Validate a result.json against coverage, honesty and reproducibility rules.

Stdlib only. Prints a JSON report; exit 0 when no blocking issue is found.
Only fields essential to correctness are required: over-structuring a schema
makes the model spend its budget filling fields instead of reasoning.
"""
import argparse
import json
import sys

CANDIDATE_KEYS = ("candidates", "papers", "records", "items", "search_results", "documents", "literature")
ID_KEYS = ("id", "candidate_id", "paper_id", "doc_id", "uid", "key", "pmid")
CASE_ID_KEYS = ("case_id", "id", "challenge_id", "caseId", "task_id")
REQUIRED_TOP = (
    "case_id", "status", "assumptions", "input_summary", "dedup_summary",
    "records", "ranking", "ranking_rules", "evidence_log", "uncertainty",
    "change_record", "screening_summary",
)
REQUIRED_RECORD = (
    "work_unit_id", "member_ids", "title", "decision", "rationale",
    "evidence_quote", "source_locator", "confidence", "scores", "score",
    "evidence_level", "evidence_role", "priority_zone",
)
FORBIDDEN_TOKENS = (
    "PLAYGROUND" + "_TOKEN",
    "api" + "_key",
    "api" + "-key",
    "pass" + "word",
    "asp" + "_",
)
FORBIDDEN_FIELDS = ("prepared_answer", "expected_answer", "hidden_test", "fabricated_score")


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def find_candidate_list(case):
    scopes = [case]
    scopes += [v for v in case.values() if isinstance(v, dict)]
    for scope in scopes:
        for key in CANDIDATE_KEYS:
            if isinstance(scope.get(key), list):
                return scope[key]
    for scope in scopes:
        for value in scope.values():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                if any(k in value[0] for k in ID_KEYS) or "title" in value[0]:
                    return value
    return []


def candidate_ids(case):
    ids = set()
    for i, item in enumerate(find_candidate_list(case)):
        if isinstance(item, dict):
            for key in ID_KEYS:
                if item.get(key) not in (None, ""):
                    ids.add(str(item[key]))
                    break
            else:
                ids.add("idx-%03d" % (i + 1))
        else:
            ids.add("idx-%03d" % (i + 1))
    return ids


def get_case_id(case):
    for key in CASE_ID_KEYS:
        if case.get(key) not in (None, ""):
            return str(case[key])
    return None


def walk_strings(obj, path="$"):
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from walk_strings(value, path + "." + str(key))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            yield from walk_strings(value, "%s[%d]" % (path, i))
    elif isinstance(obj, str):
        yield path, obj


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True)
    parser.add_argument("--result", required=True)
    args = parser.parse_args()

    issues = []
    warnings = []
    case = load_json(args.case)
    result = load_json(args.result)

    case_id = get_case_id(case)
    if case_id and str(result.get("case_id")) != case_id:
        issues.append("case_id mismatch: %r != %r" % (result.get("case_id"), case_id))

    for key in REQUIRED_TOP:
        if key not in result:
            issues.append("missing top-level field: %s" % key)
    for key in FORBIDDEN_FIELDS:
        if key in result:
            issues.append("forbidden field: %s" % key)
    for path, text in walk_strings(result):
        lowered = text.lower()
        for token in FORBIDDEN_TOKENS:
            if token.lower() in lowered:
                issues.append("credential-like token %r at %s" % (token, path))
                break

    records = result.get("records") or []
    if not isinstance(records, list):
        issues.append("records must be a list")
        records = []
    if not records and result.get("status") != "completed_empty":
        issues.append("records is empty but status is not completed_empty")

    seen_wu = set()
    covered = set()
    for i, record in enumerate(records):
        if not isinstance(record, dict):
            issues.append("records[%d] is not an object" % i)
            continue
        for key in REQUIRED_RECORD:
            if key not in record:
                issues.append("records[%d] missing %s" % (i, key))
        wu = str(record.get("work_unit_id"))
        if wu in seen_wu:
            issues.append("duplicate work_unit_id: %s" % wu)
        seen_wu.add(wu)
        for mid in record.get("member_ids") or []:
            covered.add(str(mid))
        decision = record.get("decision")
        if decision not in ("include", "pending", "exclude"):
            issues.append("records[%d] invalid decision %r" % (i, decision))
        if decision == "include" and record.get("evidence_role") not in ("core_evidence", "method_reference"):
            issues.append("records[%d] include without acceptable evidence_role" % i)
        if decision == "exclude" and not str(record.get("rationale") or "").strip():
            issues.append("records[%d] exclude without rationale" % i)
        if record.get("score") is None:
            issues.append("records[%d] score missing" % i)
        quote = record.get("evidence_quote")
        evidence_fit = (record.get("scores") or {}).get("evidence_fit")
        if (quote is None or quote == "") and evidence_fit not in (0, "0", None):
            issues.append("records[%d] empty evidence_quote but evidence_fit=%r" % (i, evidence_fit))

    original_ids = candidate_ids(case)
    missing = sorted(original_ids - covered)
    if missing:
        issues.append("uncovered original candidate ids: %s" % ", ".join(missing[:20]))

    ranking = result.get("ranking") or []
    if not isinstance(ranking, list):
        issues.append("ranking must be a list")
    else:
        ranked_ids = [str(item.get("work_unit_id")) for item in ranking if isinstance(item, dict)]
        if len(ranked_ids) != len(set(ranked_ids)):
            issues.append("ranking contains duplicate work_unit_id")
        if len(ranked_ids) != len(records):
            issues.append("ranking length %d != records length %d" % (len(ranked_ids), len(records)))
        ranks = [item.get("rank") for item in ranking if isinstance(item, dict)]
        if ranks != list(range(1, len(ranks) + 1)):
            issues.append("ranking ranks are not 1..N in order")

    uncertainty_ids = {str(u.get("work_unit_id")) for u in (result.get("uncertainty") or []) if isinstance(u, dict)}
    for i, record in enumerate(records):
        if record.get("decision") == "pending" and str(record.get("work_unit_id")) not in uncertainty_ids:
            warnings.append("records[%d] pending without uncertainty entry" % i)

    for field in result.get("output_contract_fields") or []:
        if field not in result:
            issues.append("output_contract field not mirrored: %s" % field)
    for field, status in (result.get("contract_field_status") or {}).items():
        if status == "not_provided":
            warnings.append("output_contract field not provided by input/findings: %s" % field)

    if not result.get("diagnostics"):
        warnings.append("diagnostics (title-keyword baseline) missing")

    report = {
        "ok": not issues,
        "issues": issues,
        "warnings": warnings,
        "records": len(records),
        "ranking": len(result.get("ranking") or []),
        "uncovered": len(missing),
        "status": result.get("status"),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
