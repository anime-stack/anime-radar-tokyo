"""Product pool: researched products stored once, reused by many daily posts.

Data:   ledger/products.csv (one row per product, newest values win)
Images: pool/img/<product_id>.<ext>   (+ cached cut-out <same>.cut.png made by render.py)

Commands:
  python pool.py add '<json>'           add/update a product; downloads image_url into pool/img if missing
  python pool.py stats                  counts by series / kind, stale used prices, pool health
  python pool.py list [filters]         usable products, one JSON per line
        --series "ONE PIECE"  --kind new|used|kuji  --format lineup  --max-age-days 7 (used prices)
  python pool.py migrate                one-off: add new columns to products.csv, link images found in media/*/src
"""
import csv
import json
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).parent
PRODUCTS = ROOT / "ledger" / "products.csv"
IMG = ROOT / "pool" / "img"
FIELDS = [
    "product_id", "series", "character", "name", "category", "maker",
    "price", "currency", "price_region", "price_checked", "release_date",
    "image_url", "source_url", "image_license", "credit",
    "kind", "image_path", "extra", "added",
]
# kind: new (maker release/preorder/restock) | used (second-hand price) | kuji (Ichiban Kuji prize)
# extra: JSON text for kind-specific facts, e.g. {"kuji":"…","prize":"A","start":"2027-03-12","per_draw":850,"size":"26 cm","shop":"Mandarake"}
POOL_TARGET = 150   # usable products the daily run wants to choose from
USED_PRICE_MAX_AGE = 7


def read():
    if not PRODUCTS.exists():
        return {}
    with PRODUCTS.open(newline="", encoding="utf-8") as f:
        rows = {}
        for r in csv.DictReader(f):
            rows[r["product_id"]] = {k: r.get(k, "") for k in FIELDS}
        return rows


def write(rows):
    with PRODUCTS.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows.values():
            w.writerow({k: r.get(k, "") for k in FIELDS})


def download(pid, url):
    IMG.mkdir(parents=True, exist_ok=True)
    ext = Path(url.split("?")[0]).suffix.lower() or ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"
    out = IMG / f"{pid}{ext}"
    if out.exists() and out.stat().st_size > 2000:
        return out
    r = subprocess.run(["curl", "-sL", "--max-time", "30", "-o", str(out), url])
    if r.returncode != 0 or not out.exists() or out.stat().st_size < 2000:
        out.unlink(missing_ok=True)
        return None
    return out


def age_days(d):
    try:
        return (date.today() - datetime.fromisoformat(d).date()).days
    except ValueError:
        return 9999


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    rows = read()
    if cmd == "add":
        item = json.loads(argv[2])
        pid = item["product_id"]
        row = {**rows.get(pid, {}), **{k: v for k, v in item.items() if k in FIELDS}}
        if isinstance(item.get("extra"), dict):
            row["extra"] = json.dumps(item["extra"], ensure_ascii=False)
        row.setdefault("added", date.today().isoformat())
        if not row.get("added"):
            row["added"] = date.today().isoformat()
        if row.get("image_url") and not (row.get("image_path") and (ROOT / row["image_path"]).exists()):
            p = download(pid, row["image_url"])
            row["image_path"] = str(p.relative_to(ROOT)) if p else ""
        rows[pid] = row
        write(rows)
        print("ok" if row.get("image_path") else "ok (NO IMAGE - not usable until an image is downloaded)")
    elif cmd == "stats":
        usable = [r for r in rows.values() if r.get("image_path") and (ROOT / r["image_path"]).exists()]
        by_series, by_kind = {}, {}
        for r in usable:
            by_series[r["series"]] = by_series.get(r["series"], 0) + 1
            by_kind[r.get("kind") or "?"] = by_kind.get(r.get("kind") or "?", 0) + 1
        stale = [r["product_id"] for r in usable if r.get("kind") == "used" and age_days(r["price_checked"]) > USED_PRICE_MAX_AGE]
        print(json.dumps({"usable": len(usable), "target": POOL_TARGET, "needs_research": len(usable) < POOL_TARGET,
                          "by_kind": by_kind, "by_series": dict(sorted(by_series.items(), key=lambda x: -x[1])),
                          "stale_used_prices": stale}, ensure_ascii=False, indent=1))
    elif cmd == "list":
        args = argv[2:]
        opt = {args[i].lstrip("-"): args[i + 1] for i in range(0, len(args) - 1, 2)}
        import ledger
        used_recent = ledger.posted_product_ids(ledger.PRODUCT_COOLDOWN_DAYS, opt.get("format")) if opt.get("format") else set()
        for r in rows.values():
            if not (r.get("image_path") and (ROOT / r["image_path"]).exists()):
                continue
            if opt.get("series") and r["series"].lower() != opt["series"].lower():
                continue
            if opt.get("kind") and r.get("kind") != opt["kind"]:
                continue
            if r.get("kind") == "used" and age_days(r["price_checked"]) > int(opt.get("max-age-days", USED_PRICE_MAX_AGE)):
                continue
            if r["product_id"] in used_recent:
                continue
            print(json.dumps(r, ensure_ascii=False))
    elif cmd == "migrate":
        srcs = {p.stem: p for p in ROOT.glob("media/*/src/*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") and ".cut" not in p.name}
        linked = 0
        for pid, r in rows.items():
            if not r.get("kind"):
                cat = (r.get("category") or "").lower()
                r["kind"] = "kuji" if pid.startswith("1kuji") or "kuji" in cat else ("used" if "used" in (r.get("price_region") or "").lower() else "new")
            r.setdefault("added", r.get("price_checked", ""))
            if not r.get("added"):
                r["added"] = r.get("price_checked", "")
            if not r.get("image_path"):
                p = srcs.get(pid)
                if p:
                    IMG.mkdir(parents=True, exist_ok=True)
                    dst = IMG / f"{pid}{p.suffix.lower()}"
                    if not dst.exists():
                        dst.write_bytes(p.read_bytes())
                    r["image_path"] = str(dst.relative_to(ROOT))
                    linked += 1
        write(rows)
        print(f"migrated {len(rows)} products, linked {linked} images")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
