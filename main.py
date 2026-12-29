"""Compare keyed CSV snapshots and report added, removed and changed rows."""
import argparse
import csv
import io
import json
import sys
from pathlib import Path


def load_table(path, key):
    with Path(path).open("rb") as source:
        data = source.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise ValueError("CSV exceeds 5 MiB")
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True)
    header = next(reader, [])
    if not header or any(not name for name in header) or len(set(header)) != len(header) or key not in header:
        raise ValueError("header names must be unique/nonempty and contain the key column")
    records = {}
    key_index = header.index(key)
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError("record length does not match header")
        identity = row[key_index]
        if not identity.strip() or len(identity) > 128 or identity in records:
            raise ValueError("keys must be unique, nonblank and at most 128 characters")
        records[identity] = dict(zip(header, row))
        if len(records) > 10000:
            raise ValueError("at most 10000 records per table")
    return header, records


def reconcile(before, after, key, ignore=()):
    old_header, old = before
    new_header, new = after
    if set(old_header) != set(new_header) or key not in old_header:
        raise ValueError("both tables must have the same column names")
    ignored = set(ignore)
    if key in ignored or not ignored <= set(old_header):
        raise ValueError("ignored columns must exist and cannot include the key")
    columns = sorted(set(old_header) - ignored - {key})
    added = [new[identity] for identity in sorted(new.keys() - old.keys())]
    removed = [old[identity] for identity in sorted(old.keys() - new.keys())]
    changed = []
    unchanged = 0
    for identity in sorted(old.keys() & new.keys()):
        changes = {column: {"before": old[identity][column], "after": new[identity][column]}
                   for column in columns if old[identity][column] != new[identity][column]}
        if changes:
            changed.append({"key": identity, "changes": changes})
        else:
            unchanged += 1
    return {"summary": {"added": len(added), "removed": len(removed), "changed": len(changed), "unchanged": unchanged},
            "added": added, "removed": removed, "changed": changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--key", default="id")
    parser.add_argument("--ignore", action="append", default=[], metavar="COLUMN")
    parser.add_argument("--check", action="store_true", help="exit 1 when differences exist")
    args = parser.parse_args()
    try:
        result = reconcile(load_table(args.before, args.key), load_table(args.after, args.key), args.key, args.ignore)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        different = any(result["summary"][name] for name in ("added", "removed", "changed"))
        return int(args.check and different)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
