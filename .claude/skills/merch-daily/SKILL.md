---
name: merch-daily
description: Daily run for Anime Radar Tokyo — plan, research, render, review and save Instagram posts as Buffer drafts. Use when asked to make today's posts.
---

# Daily run

Read `.claude/skills/merch-rules/SKILL.md` first. Work in the repo root. Never publish — drafts only.

## 0. Setup
- Network pre-check first: `for u in https://www.goodsmile.com/en/ https://www.amiami.com/eng/ https://raw.githubusercontent.com/anime-stack/anime-radar-tokyo/main/README.md; do curl -s -o /dev/null -w "%{http_code} $u\n" --max-time 15 "$u"; done`.
  If raw.githubusercontent.com or all image hosts fail (000/403), stop: write the report (which hosts failed) and push it. Don't research.
- `python -m pip install pillow` only if `python -c "import PIL"` fails (always use `python -m pip`; plain pip may point at another Python).
- Try `python -m pip install "rembg[cpu]"` for AI background removal (optional; render.py falls back to plain-background removal if it fails).
- Today = date in Asia/Tokyo. Make `work/` (git-ignored) and `media/<today>/`.

## 0.5 Pool check (keeps daily runs cheap)
- `python pool.py stats`. If today is Monday or Thursday (JST), or `needs_research` is true, run
  `.claude/skills/merch-research/SKILL.md` first. Otherwise do NOT research broadly today.
- Daily web use is limited to: re-checking used prices listed in `stale_used_prices` that you plan to use (or skip those items),
  and at most a quick check of maker news pages for big same-day announcements (a new Ichiban Kuji, a ONE PIECE reveal).

## 1. Plan (target: N posts, default 10)
- `python ledger.py recent 14` and `python ledger.py mix 10` → pick pillars to move toward 40/30/30.
- Pick N themes, each = pillar + format + series (+ angle) — see Post formats in merch-rules. No series + pillar repeated back to back.
- Read `sources.yaml` for where to look.

## 2. Assemble each theme from the pool
- `python pool.py list --series "<series>" --kind <new|used|kuji> --format <format>` → pick 4 or 6 products (9 only for an overview post).
  Image paths are `image_path` in the pool (already downloaded, usually already cut out). Facts come from the pool row — no re-research. For each: name, maker, price + type, release month, source_url, image URL, image_license, credit.
- `python ledger.py check-product <product_id> <format>` → skip DUPLICATE; `python ledger.py check-combo "id1|id2|..."` before rendering (product_id = maker-slug + official product code/JAN, or maker-slug + url slug).
- If a theme can't reach 4 verified products → swap to a backup theme from another pillar. Never guess data.

## 3. Render
- Write `media/<today>/post-<n>.json` (schema in render.py) with image paths pointing at `pool/img/...` (no copying),
  so any post can be re-rendered later. Also save the caption as `media/<today>/post-<n>.txt`.
- Run `python reel.py media/<today>/post-<n>.json media/<today>/post-<n>.mp4 --still media/<today>/post-<n>.png` (run reel.py one post at a time — never in parallel: rembg uses ~3.4 GB RAM per process and parallel runs get killed; needs ffmpeg; if ffmpeg is missing, install it or fall back to an image post and say so in the report).
- Exit 2 (QA_FAIL) → fix the data or drop/swap products, re-run. Never draft a failed render.
- Open the PNG (Read tool) and check: text not cut, prices visible, cut-outs clean (no leftover background boxes or missing parts), title matches content. If a cut-out looks bad, pick a different image of that product (white-background shot) or drop it.

## 4. Caption
- Follow caption style in merch-rules. Check spelling, prices and names against your research notes.

## 5. Publish images (public URLs)
- `git add media/<today> ledger pool && git commit -m "posts <today>"` then push to `main`
  (`git push origin HEAD:main`). Images must be on main so the URL stays valid until Buffer publishes.
- URL = `https://raw.githubusercontent.com/anime-stack/anime-radar-tokyo/main/media/<today>/post-<n>.mp4` (PNG URL only for the image fallback)
- Confirm each URL returns HTTP 200 (`curl -sI URL | head -1`) before drafting.

## 6. Buffer drafts (Buffer connector)
- Drafts only — the owner checks every post and schedules it himself. Never schedule or publish.
- Order and slots (JST, starting the evening of the run day):
  1) 20:00 2) 21:30 3) 23:00 → owner posts these himself and adds trending audio → schedulingType **notification**.
  4) 01:00 5) 02:30 6) 04:00 7) 05:30 8) 08:00 9) 09:30 10) 11:00 → auto-publish → schedulingType **automatic**.
  Put the strongest posts in slots 8–10 (US prime time). Number the posts in slot order and create the drafts in that order.
- Organization "My organization", channel anime.radar.tokyo, channelId `6b100ac38541f09ecb1b866c`.
- `create_post`: saveToDraft true, schedulingType per slot (above), metadata.instagram {type: reel, shouldShareToFeed: true},
  assets = [{video: {url: <mp4 raw URL>, metadata: {thumbnailOffset: 0}}}], text = caption.
  Image fallback only if the reel failed: type post + [{image: {url: <png URL>, metadata: {altText}}}].
- On 429: wait retryAfter, retry once. On other errors: note it, continue with the next post.

## 7. Record + report
- For each post: `python ledger.py add-post '<json>'` with buffer_post_id and status (drafted / failed).
- Write `reports/<today>.md`: a schedule table first (slot time, auto/notification, title, Buffer id) so the owner can schedule quickly, then posts made (title, pillar, format, products), skipped items and why, anything needing the owner's check.
- Commit and push ledger + report to `main`.
