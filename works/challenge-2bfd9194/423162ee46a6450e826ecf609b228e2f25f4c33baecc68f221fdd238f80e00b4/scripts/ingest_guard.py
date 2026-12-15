"""Build a local research file library from read-only sources. Python 3.10+."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import unicodedata
import uuid


MISSING = "未提供"
KEYS = {"项目": "project", "年份": "year", "数据类型": "data_type"}


def path_ok(path):
    return not (path.is_symlink() or
                (path.exists() and getattr(path.lstat(), "st_file_attributes", 0) & 1024))


def child(root, relative):
    """Do not allow filenames from tables or an existing ledger to escape the root."""
    parts = PurePosixPath(relative).parts
    if not parts or any(p in ("..", "/", ".") or re.search(r"[:\\]", p) for p in parts):
        raise ValueError("unsafe_path")
    for part in parts:
        root = root / part
        if not path_ok(root):
            raise ValueError("linked_path")
    return root


def sha(path):
    if not path.is_file():
        raise ValueError("not_regular")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def write(path, text):
    # Commit only complete reports. Repeated imports leave identical files untouched.
    data = text.encode("utf-8")
    if path.exists() and path.read_bytes() == data:
        return
    tmp = path.with_name("." + uuid.uuid4().hex)
    with tmp.open("xb") as f:
        f.write(data)
    os.replace(tmp, path)


def safe_name(value):
    text = unicodedata.normalize("NFC", str(value))
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip(" .") or MISSING
    if re.match(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", text, re.I):
        text = "_" + text
    return text[:40]


def inventory(root, excluded, log):
    pending = [root]
    while pending:
        parent = pending.pop()
        try:
            entries = sorted(parent.iterdir())
        except OSError:
            log("skip", parent.relative_to(root).as_posix(), "directory_unreadable")
            continue
        for path in entries:
            name = path.relative_to(root).as_posix()
            if name in excluded:
                continue
            try:
                if not path_ok(path):
                    log("skip", name, "linked_path")
                elif path.is_dir():
                    pending.append(path)
                elif path.is_file():
                    before = path.stat()
                    digest = sha(path)
                    after = path.stat()
                    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
                        log("skip", name, "changed_during_read")
                        continue
                    yield dict(source=name, sha256=digest, size=before.st_size,
                               mode=stat.filemode(before.st_mode), mtime_ns=before.st_mtime_ns,
                               normalized=safe_name(path.name))
                else:
                    log("skip", name, "special_file")
            except OSError:
                log("skip", name, "file_unreadable")


def read_table(path, log):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t" if path.suffix.lower() == ".tsv" else ",")
        if not reader.fieldnames or "path" not in reader.fieldnames:
            raise ValueError("metadata_requires_path")
        for row in reader:
            name = row["path"]
            if not name or name in rows or None in row:
                log("metadata_conflict", name or "", "check_table")
                rows[name] = {}
            else:
                rows[name] = {k: v.strip() for k, v in row.items() if v and v.strip()}
    return rows


def enrich(row, case, table, fields, log):
    name = row["source"]
    meta = table.get(name, {})
    values, origins = {}, {}
    for k in fields:
        if k in meta:
            values[k], origins[k] = meta[k], f'{case["metadata_file"]}:{name}#{k}'
        elif case.get("defaults", {}).get(k) not in ("", None):
            values[k], origins[k] = str(case["defaults"][k]), "case.json#defaults/" + k
        else:
            values[k] = origins[k] = MISSING
            log("missing_metadata", name, k)
    aliases = case.get("aliases", {}).get(name, [])
    if isinstance(aliases, str):
        aliases = [aliases]
    if meta.get("alias"):
        aliases = [*aliases, meta["alias"]]
    note = meta.get("version_note") or case.get("version_notes", {}).get(name, "")
    row.update(metadata=values, provenance=origins, aliases=sorted(set(aliases)), version_note=note)


def store(root, out, row, template, current):
    digest = row["sha256"]
    if current:
        relative = current
    else:
        dirs = [safe_name(row["metadata"][k]) for k in template]
        relative = "/".join(["library", *dirs, digest + "__" + row["normalized"]])
    dest = child(out, relative)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with child(root, row["source"]).open("rb") as src, dest.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
        action = "restored" if current else "added"
    else:
        action = "no_op" if current else "recovered"
    if not dest.is_file() or sha(dest) != digest:
        raise ValueError("hash_mismatch")
    return relative, action


def versions(rows, log):
    groups = {}
    for row in rows:
        name = unicodedata.normalize("NFC", PurePosixPath(row["source"]).name).casefold()
        groups.setdefault(name, {}).setdefault(row["sha256"], row)
    result = []
    for name, group in sorted(groups.items()):
        if len(group) < 2:
            continue
        ordered = sorted(group.values(), key=lambda r: (r["mtime_ns"], r["sha256"]))
        known = len({r["mtime_ns"] for r in ordered}) == len(ordered)
        basis = "mtime_ns" if known else "关系不确定"
        log("name_conflict" if known else "ambiguous_version", name, basis)
        items = []
        for i, r in enumerate(ordered):
            prev = ordered[i - 1] if known and i else None
            nxt = ordered[i + 1] if known and i + 1 < len(ordered) else None
            items.append(dict(source=r["source"], sha256=r["sha256"], mtime_ns=r["mtime_ns"],
                              version_note=r["version_note"], predecessor=prev and prev["sha256"],
                              successor=nxt and nxt["sha256"],
                              size_delta=r["size"] - prev["size"] if prev else None))
        result.append(dict(name=name, basis=basis, versions=items))
    return result


def build_index(rows):
    index = {}
    for r in rows:
        for term in [r["source"], *r["aliases"], r["version_note"], *r["metadata"].values()]:
            if term and term != MISSING:
                index.setdefault(term.casefold(), set()).add(r["sha256"])
    return {k: sorted(ids) for k, ids in sorted(index.items())}


def run(root, out, rebuild):
    case = json.loads(child(root, "case.json").read_text(encoding="utf-8-sig"))
    case_id = case["case_id"]
    if not isinstance(case_id, (str, int)) or not str(case_id).strip():
        raise ValueError("missing_case_id")
    operations, problems = [], []

    def log(action, source, detail):
        message = dict(action=action, source=source, detail=detail)
        operations.append(message)
        if action not in {"name_conflict", "duplicate", "added", "restored", "recovered",
                          "no_op", "rebuild", "new_source"}:
            problems.append(message)

    ledger = child(out, "ingest_ledger.json")
    records, targets = {}, {}
    if ledger.exists():
        saved = json.loads(ledger.read_text(encoding="utf-8"))
        if saved["case_id"] != case_id:
            raise ValueError("wrong_ledger")
        for row in saved["records"]:
            if not row["target"].startswith("library/"):
                raise ValueError("wrong_target")
            records[row["source"], row["sha256"]] = row
            targets[row["sha256"]] = row["target"]
    elif rebuild:
        raise ValueError("missing_ledger")

    added = 0
    if rebuild:
        log("rebuild", "ingest_ledger.json", "verify_sha256")
        for issue in saved.get("source_issues", []):
            log(issue["action"], issue["source"], issue["detail"])
    else:
        exclude = {"case.json", "task.md"}
        table = {}
        if case.get("metadata_file"):
            table = read_table(child(root, case["metadata_file"]), log)
            exclude.add(PurePosixPath(case["metadata_file"]).as_posix())
        template = [KEYS.get(k, k) for k in case.get("directory_template", "").split("/") if k]
        fields = sorted(set(template + case.get("metadata_fields", [])))
        scanned = sorted(inventory(root, exclude, log), key=lambda r: (len(r["source"]), r["source"]))
        paths = {r["source"] for r in scanned}
        declared = set(table) | set(case.get("aliases", {})) | set(case.get("version_notes", {}))
        for name in sorted(declared - paths):
            log("skip", name, "declared_only")
        for name in sorted({source for source, _ in records} - paths - declared):
            log("skip", name, "source_missing_preserve_history")
        for row in scanned:
            name, digest = row["source"], row["sha256"]
            enrich(row, case, table, fields, log)
            try:
                target, action = store(root, out, row, template, targets.get(digest))
            except (ValueError, OSError) as error:
                log("hash_mismatch" if str(error) == "hash_mismatch" else "skip", name, "check_copy")
                continue
            if digest not in targets:
                added += 1
                targets[digest] = target
            elif action == "no_op" and (name, digest) not in records:
                action = "new_source"
            log(action, name, target)
            row["target"] = target
            records[name, digest] = row
        write(ledger, encode(dict(case_id=case_id, records=[records[k] for k in sorted(records)],
                                  source_issues=problems)))

    verified = set()
    for digest, target in targets.items():
        try:
            if sha(child(out, target)) == digest:
                verified.add(digest)
                continue
        except (OSError, ValueError):
            pass
        log("hash_mismatch", target, "restore_from_verified_source")
    rows = [records[k].copy() for k in sorted(records) if k[1] in verified]
    canonical = {}
    for row in sorted(rows, key=lambda r: (len(r["source"]), r["source"])):
        name = row["source"]
        first = canonical.setdefault(row["sha256"], name)
        row.update(status="stored" if first == name else "duplicate",
                   duplicate_of="" if first == name else first)
        if first != name:
            log("duplicate", name, first)
    chains = versions(rows, log)
    index = build_index(rows)
    index_data = encode(index)
    write(child(out, "index.json"), index_data)
    searches = {}
    for query in case.get("queries", []):
        if not isinstance(query, str) or not query.strip():
            log("invalid_query", "case.json", "expected_text")
            continue
        searches[query] = sorted({d for term, ids in index.items() if query.casefold() in term for d in ids})
    write(child(out, "versions.json"), encode(chains))
    buffer = io.StringIO(newline="")
    columns = ("source", "sha256", "size", "mtime_ns", "mode", "normalized", "target",
               "status", "duplicate_of", "metadata", "provenance", "aliases", "version_note")
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        writer.writerow({k: json.dumps(v, ensure_ascii=False, sort_keys=True) if isinstance(v, (dict, list))
                         else v for k, v in row.items()})
    write(child(out, "manifest.csv"), buffer.getvalue())
    field_count = sum(len(r["metadata"]) for r in rows)
    filled = sum(v != MISSING for r in rows for v in r["metadata"].values())
    result = dict(case_id=case_id, files=rows, versions=chains, operations=operations,
                  directories=sorted({str(PurePosixPath(r["target"]).parent) for r in rows}),
                  searches=searches, index_sha256=hashlib.sha256(index_data.encode()).hexdigest(),
                  summary=dict(sources=len(rows), unique=len(verified), added=added, chains=len(chains),
                               skipped=sum(op["action"] == "skip" for op in operations),
                               field_fill=filled / field_count if field_count else None),
                  uncertainties=problems, recovery="核对日志后另建空目录重导，或从已核实的台账重建索引。",
                  status="complete")
    if case.get("archive"):
        archive = [dict(source=r["source"], target=r["target"], sha256=r["sha256"],
                        retention=r["metadata"].get("retention", MISSING),
                        access=r["metadata"].get("access", MISSING)) for r in rows]
        write(child(out, "archive.json"), encode(archive))
        result["archive"] = archive
        if any(MISSING in (r["retention"], r["access"]) for r in archive):
            log("missing_metadata", "archive.json", "retention/access")
    for k in case.get("output_contract", {}):
        if k not in result:
            result[k] = None
            log("needs_review", "output_contract", k)
    if not rows:
        log("no_files", "", "supply_files")
    result["status"] = "failed" if not rows else "partial" if problems else "complete"
    write(child(out, "ops.log"), "".join(json.dumps(op, ensure_ascii=False) + "\n" for op in operations))
    write(child(out, "result.json"), encode(result))
    return 2 if not rows else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--rebuild", action="store_true", help="verify objects and rebuild index from ledger")
    args = parser.parse_args()
    root, out = args.input.resolve(), args.out.resolve()
    if not root.is_dir() or root == out or root in out.parents or out in root.parents:
        parser.error("use separate input and output trees")
    out.mkdir(parents=True, exist_ok=True)
    try:
        return run(root, out, args.rebuild)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, csv.Error) as error:
        # Do not replace the last known-good report on a failed recovery.
        failure = dict(status="failed", error=type(error).__name__,
                       recovery="检查 case.json、伴随表和台账，在新的输出目录重试。")
        try:
            failure["case_id"] = json.loads(child(root, "case.json").read_text(encoding="utf-8-sig"))["case_id"]
        except (OSError, ValueError, TypeError, KeyError):
            failure["case_id"] = None
        name = "failure.json" if (out / "result.json").exists() else "result.json"
        write(child(out, name), encode(failure))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
