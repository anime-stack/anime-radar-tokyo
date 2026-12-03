---
name: merch-research
description: Fill the Anime Radar Tokyo product pool (ledger/products.csv + pool/img) with verified products. Run on Mondays and Thursdays, or whenever the pool is short.
---

# Pool research

Goal: a pool of 150+ usable, verified products so daily runs only assemble posts (cheap) instead of researching (expensive).
Read `.claude/skills/merch-rules/SKILL.md` for fact/price/image rules first.

## When
- `python pool.py stats` → research if today is Monday or Thursday (JST), or `needs_research` is true, or a series the plan needs has < 8 products.
- Budget: aim to add 60–100 products per research session, then stop. Don't re-research products already in the pool.

## What to collect (balance)
- new (~60%): newly announced / preorder / restock items from makers in `sources.yaml`, across the focus series (ONE PIECE most).
- kuji (~15%): every newly announced Ichiban Kuji for focus series (all prizes of the set, `extra` = kuji name, prize, start date, per-draw price, size, where sold).
- used (~25%): prize figures (Banpresto/SEGA/FuRyu/Taito…) and other bargains at used shops (Mandarake, Suruga-ya…), price + shop in `extra`; image = maker's official image of that prize.
- Also collect alternate angles cheaply: when a page lists several items of one character or line, take them all (feeds character collections and high-vs-low posts).

## How
- One product = `python pool.py add '<json>'` with: product_id (maker-slug + official code/JAN, or maker-slug + URL slug), series,
  character, name (official English, or a faithful translation — mark translated names in extra.note), category, maker,
  price (number), currency, price_region ("JP retail tax incl." / "used at Mandarake tax incl."), price_checked (today),
  release_date (YYYY-MM), image_url (largest maker image, plain background preferred), source_url, image_license, credit, kind, extra.
- `pool.py add` downloads the image. If it prints NO IMAGE, retry another image URL or drop the product.
- Pre-make cut-outs once so daily runs are fast: after adding, run
  `python -c "import render,sys;[render.product_layer(p,600,600) for p in sys.argv[1:]]" pool/img/<new files>` (one process, sequential; skips files already cut).
- Never guess prices or dates. Skip anything you can't verify on the source page.

## Finish
- `python pool.py stats`, then commit `ledger/products.csv` and `pool/` to main and push.
- Add a short "Pool research" section to today's report: products added by kind/series, pool size, anything blocked.
