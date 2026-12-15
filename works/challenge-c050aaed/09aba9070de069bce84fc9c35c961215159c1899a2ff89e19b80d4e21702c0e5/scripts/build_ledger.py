"""archive-integrity-ledger: 只读输入，产出可回溯台账。纯标准库。
用法: python build_ledger.py <materials_dir> <case_id> [--out /app/output/result.json]
"""
import hashlib
import json
import os
import re
import sys
import time

CHUNK = 1 << 20
NOISE = re.compile(r"(?i)(\s*\(\d+\)|\s*[_-]?(copy|副本|backup|final|v\d+))")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


def doc_key_of(path, explicit=None):
    if explicit:
        return explicit, "manifest"
    stem = os.path.splitext(os.path.basename(path))[0]
    stem = NOISE.sub("", stem).strip() or os.path.splitext(os.path.basename(path))[0]
    return stem, "filename"


def walk(materials_dir):
    found = []
    for root, dirs, files in os.walk(materials_dir):
        for name in sorted(files):
            p = os.path.join(root, name)
            rel = os.path.relpath(p, materials_dir)
            found.append((rel, p))
    return found


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    materials_dir, case_id = sys.argv[1], sys.argv[2]
    out = "/app/output/result.json"
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]

    started = time.time()
    docs, skipped, failed, conflicts, uncertainty = [], [], [], [], []
    by_hash = {}

    for rel, p in walk(materials_dir):
        try:
            st = os.stat(p)
            if not os.access(p, os.R_OK):
                skipped.append({"path": rel, "status": "skipped", "error": "permission_denied"})
                continue
            h = sha256_of(p)
        except Exception as e:
            failed.append({"path": rel, "status": "failed", "error": type(e).__name__})
            continue
        loc = {"path": rel, "byte_size": st.st_size, "mtime": int(st.st_mtime), "ext": os.path.splitext(rel)[1]}
        if h in by_hash:
            by_hash[h]["locations"].append(loc)
            continue
        key, basis = doc_key_of(p)
        rec = {"doc_key": key, "key_basis": [basis], "sha256": h, "locations": [loc],
               "versions": [{"sha256": h, "label": "head", "mtime": int(st.st_mtime), "note": ""}],
               "meta": {"source": materials_dir, "readable": True},
               "missing_fields": ["title", "authors", "year"], "status": "ok",
               "uncertainty": [] if basis == "manifest" else ["doc_key 依据仅为文件名主干"]}
        by_hash[h] = rec
        docs.append(rec)

    # 按 doc_key 归并版本组
    groups = {}
    for r in docs:
        groups.setdefault(r["doc_key"], []).append(r)
    for key, rs in groups.items():
        if len(rs) > 1:
            rs.sort(key=lambda r: (r["versions"][0]["mtime"], r["sha256"]), reverse=True)
            for i, r in enumerate(rs):
                r["versions"][0]["label"] = "head" if i == 0 else "superseded"
            uncertainty.append({"doc_key": key, "note": "同 doc_key 多哈希，已按时间与哈希归并版本组"})

    # 同名不同内容冲突
    names = {}
    for r in docs:
        for l in r["locations"]:
            names.setdefault(os.path.basename(l["path"]), set()).add(r["sha256"])
    for n, hs in names.items():
        if len(hs) > 1:
            conflicts.append({"type": "name_collision", "name": n, "sha256": sorted(hs)})

    indexes = {
        "by_doc_key": {r["doc_key"]: r["sha256"] for r in docs},
        "by_sha256": {r["sha256"]: [l["path"] for l in r["locations"]] for r in docs},
        "by_tag": {},
    }
    for r in docs:
        for l in r["locations"]:
            tag = os.path.splitext(l["path"])[1].lstrip(".").lower() or "none"
            indexes["by_tag"].setdefault(tag, []).append(l["path"])

    result = {"case_id": case_id, "skill": "archive-integrity-ledger", "skill_version": "1.0.0",
              "run": {"started_at": started, "finished_at": time.time(), "rerun_of": None},
              "documents": docs, "conflicts": conflicts, "skipped": skipped, "failed": failed,
              "indexes": indexes, "uncertainty": uncertainty, "change_log": []}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("wrote", out, "documents:", len(docs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
