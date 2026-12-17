"""Preflight check for the AWP materials index. Python 3.8+, offline.

Reads a Markdown table in the AWP materials_index.md format and reports:
- whether at least one material card exists
- whether any card id is duplicated
- whether the source/location column is empty
It does not check scientific correctness or completeness against the task.
"""
import argparse
import json
from pathlib import Path
import re

CARD = r"[MDFRC]-[1-9]\d*"


def check(materials: str) -> dict:
    cards: dict[str, set[str]] = {}
    issues: list[dict] = []

    def problem(kind: str, line: int, value: str) -> None:
        issues.append({"type": kind, "line": line, "value": value})

    for lineno, raw in enumerate(materials.splitlines(), 1):
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = [
            cell.strip().strip(" *" + chr(96))
            for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))
        ]
        if not cells or not re.fullmatch(CARD, cells[0]):
            continue
        card_id = cells[0]
        if card_id in cards:
            problem("duplicate_id", lineno, card_id)
            continue
        cards[card_id] = set(cells[1:])
        if len(cells) < 4 or not cells[3]:
            problem("empty_source", lineno, card_id)
        if len(cells) < 3 or not cells[2]:
            problem("empty_summary", lineno, card_id)

    if not cards:
        problem("empty_index", 0, "")

    status = "ok" if not issues else "review"
    return {
        "status": status,
        "card_count": len(cards),
        "issues": issues,
        "limits": "只做材料卡格式与基础完整性预检。内容口径、章节需求、文献字段真伪由后续步骤人工核对。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--materials", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.is_symlink() or args.out.resolve() == args.materials.resolve():
        parser.error("report must have its own path")
    try:
        report = check(args.materials.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError) as error:
        report = {"status": "failed", "error": type(error).__name__}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
