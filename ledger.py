"""Ledger helper: duplicate checks and record keeping (CSV, no external services).

Commands:
  python ledger.py check-product <product_id> <format> -> OK / DUPLICATE (same product in same format within 7 days)
  python ledger.py check-combo "<id1>|<id2>|..."        -> OK / DUPLICATE (exact same product set posted before)
  python ledger.py recent [days]                        -> recent posts (pillar, series, title)
  python ledger.py mix [n]                              -> pillar counts in the last n posts
  python ledger.py add-product '<json>'                 -> append to ledger/products.csv
  python ledger.py add-post '<json>'                    -> append to ledger/posts.csv
"""
import csv
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).parent / "ledger"
PRODUCTS = ROOT / "products.csv"
POSTS = ROOT / "posts.csv"

PRODUCT_FIELDS = [
    "product_id", "series", "character", "name", "category", "maker",
    "price", "currency", "price_region", "price_checked", "release_date",
    "image_url", "source_url", "image_license", "credit",
]
POST_FIELDS = [
    "post_id", "created", "pillar", "format", "series", "title", "product_ids",
    "image_urls", "buffer_post_id", "status", "notes",
]
PRODUCT_COOLDOWN_DAYS = 7   # per product + format; reuse in a different format/angle is fine


def _read(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _append(path, fields, row):
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in fields})


def posted_product_ids(days, fmt=None):
    cutoff = date.today() - timedelta(days=days)
    ids = set()
    for p in _read(POSTS):
        try:
            d = datetime.fromisoformat(p["created"]).date()
        except ValueError:
            continue
        if d >= cutoff and (fmt is None or p.get("format", "") == fmt):
            ids.update(x for x in p["product_ids"].split("|") if x)
    return ids


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "check-product":
        pid = argv[2]
        fmt = argv[3] if len(argv) > 3 else None
        print("DUPLICATE" if pid in posted_product_ids(PRODUCT_COOLDOWN_DAYS, fmt) else "OK")
    elif cmd == "check-combo":
        combo = frozenset(x for x in argv[2].split("|") if x)
        seen = any(frozenset(x for x in p["product_ids"].split("|") if x) == combo for p in _read(POSTS))
        print("DUPLICATE" if seen else "OK")
    elif cmd == "recent":
        days = int(argv[2]) if len(argv) > 2 else 14
        cutoff = date.today() - timedelta(days=days)
        for p in _read(POSTS):
            if datetime.fromisoformat(p["created"]).date() >= cutoff:
                print(f'{p["created"]}\t{p["pillar"]}\t{p["series"]}\t{p["title"]}')
    elif cmd == "mix":
        n = int(argv[2]) if len(argv) > 2 else 10
        rows = _read(POSTS)[-n:]
        counts = {"drops": 0, "value": 0, "discover": 0}
        for p in rows:
            counts[p["pillar"]] = counts.get(p["pillar"], 0) + 1
        print(json.dumps({"last": len(rows), **counts, "target": {"drops": 0.4, "value": 0.3, "discover": 0.3}}))
    elif cmd == "add-product":
        _append(PRODUCTS, PRODUCT_FIELDS, json.loads(argv[2]))
        print("added product")
    elif cmd == "add-post":
        row = json.loads(argv[2])
        row.setdefault("created", date.today().isoformat())
        _append(POSTS, POST_FIELDS, row)
        print("added post")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
