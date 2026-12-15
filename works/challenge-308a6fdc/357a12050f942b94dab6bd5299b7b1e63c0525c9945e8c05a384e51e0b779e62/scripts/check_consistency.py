"""Check literal data and source IDs in a Markdown draft. Python 3.10+, offline."""
import argparse
import json
from pathlib import Path
import re


CARD = r"[MDFRC]-[1-9]\d*"
LABEL = re.compile(rf"\[\s*({CARD}(?:\s*[,，、]\s*{CARD})*)\s*\]")
NUMBER = re.compile(
    r"(?P<operator>(?<![a-zA-Z])[pP]\s*(?:<=|>=|=|<|>|≤|≥)\s*|±\s*)?"
    r"(?P<value>[+\-−]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+\-−]?\d+)?)"
    r"(?:[ \t]*(?P<unit>[%％‰]|°[CF]|(?:[kKmMcduUnpμµ]?(?:g|L|l|m|mol|Hz|s|Pa|W|J|V)|"
    r"min|h|d|K|bp|ppm|mmHg)(?:[²³0-9]|/[a-zA-Zμµ]+)*(?![a-zA-Z])))?"
)


def numbers(text):
    for match in NUMBER.finditer(text):
        operator = "".join((match["operator"] or "").lower().split())
        unit = (match["unit"] or "").replace("％", "%")
        yield operator + match["value"].replace("−", "-") + unit


def check(draft, materials):
    cards, errors = {}, []

    def issue(kind, line, value, file="draft"):
        errors.append(dict(type=kind, file=file, line=line, value=value))

    for n, line in enumerate(materials.splitlines(), 1):
        cells = [cell.strip().strip(" *" + chr(96)) for cell in
                 re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if not re.fullmatch(CARD, cells[0]):
            continue
        key = cells[0]
        if key in cards:
            issue("duplicate_id", n, key, "materials")
            continue
        if len(cells) < 4 or not cells[2] or not cells[3]:
            issue("missing_evidence", n, key, "materials")
            continue
        # Only column 3 carries literal facts. File paths and line numbers are locators.
        values = set(numbers(LABEL.sub("", cells[2]))) if key.startswith("D-") else set()
        cards[key] = dict(line=n, location=cells[3], values=sorted(values))
    if not cards:
        issue("empty_index", 0, "", "materials")
    if not draft.strip():
        issue("empty_draft", 0, "")
    available = {v for card in cards.values() for v in card["values"]}
    used, cited, checks = set(), set(), []
    for line_no, line in enumerate(draft.splitlines(), 1):
        line = re.sub(r"^\s*(?:#+\s+)?\d+[、.]\s+", "", line)
        for sentence in re.split(r"[。！？!?；;]|\.(?=\s|$)", line):
            ids = sorted({key for label in LABEL.findall(sentence) for key in re.findall(CARD, label)})
            cited.update(ids)
            for key in ids:
                if key not in cards:
                    issue("unknown_source", line_no, key)
            for token in numbers(LABEL.sub("", sentence)):
                used.add(token)
                matches = [k for k in ids if k in cards and token in cards[k]["values"]]
                checks.append(dict(line=line_no, value=token, cited=ids, matches=matches))
                if token not in available:
                    issue("unmatched", line_no, token)
                elif not matches:
                    issue("wrong_source" if ids else "missing_tag", line_no, token)
    unused_refs = sorted(k for k in cards if k.startswith("R-") and k not in cited)
    return dict(status="review" if errors or unused_refs else "ok", checks=checks, cards=cards,
                draft_only=sorted(used - available), materials_only=sorted(available - used),
                unused_references=unused_refs, issues=errors,
                limits="只比对同句标签和已识别的数值字面量。人工核对单位、条件、因果、引用支持度和章节完整性。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", required=True, type=Path)
    parser.add_argument("--materials", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.is_symlink() or args.out.resolve() in {args.draft.resolve(), args.materials.resolve()}:
        parser.error("report must have its own path")
    try:
        report = check(args.draft.read_text(encoding="utf-8-sig"),
                       args.materials.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError) as error:
        report = {"status": "failed", "error": type(error).__name__}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return 2 if report["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
