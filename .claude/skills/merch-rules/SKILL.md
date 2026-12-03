---
name: merch-rules
description: Editorial, brand, pricing and image rules for the Anime Radar Tokyo Instagram account. Read before planning, writing or reviewing any post.
---

# Anime Radar Tokyo — rules

## Account
- Instagram @anime.radar.tokyo — "Anime merch radar, tuned to Japan". English only.
- Audience: overseas anime fans who buy merch but don't check makers/stores daily (light buyers + collectors).
- Goal now: followers who will later buy from our own EC. No selling, no affiliate links yet.
- Promise: Discover more. Collect smarter. Never miss a drop.

## Pillars (initial target mix, adjust from results)
| pillar | content | target |
|---|---|---|
| drops | new releases, preorders, restocks | 40% |
| value | cheap finds: prize figures (Banpresto, SEGA, FuRyu, Taito…) and other bargains at used/second-hand shops (Suruga-ya, Mandarake, Lashinbang, Book-Off…), price/quality comparisons | 30% |
| discover | per-character item lists, rare/unknown merch, non-figure items | 30% |

Series grouping (new releases): one series per post ("New ONE PIECE figures", "New NARUTO figures"). Mixing series is OK only for headline main characters (Luffy, Naruto, Goku, Gon, Itadori, Tanjiro…) in a cross-series post. Side characters (e.g. Iruka) only appear inside their own series' post — never as filler in a mixed post.
Series focus: ONE PIECE first (aim for at least one ONE PIECE post most days), then Dragon Ball, Naruto, Hunter x Hunter, Jujutsu Kaisen, Demon Slayer, Pokémon, Bleach, other hits.
Categories: figures, plush, acrylic stands, keychains, apparel, Ichiban Kuji, interior goods, collabs — not figures only.

## Volume and angles
- 10 posts per day (one daily batch). Quality still first: a weak post is replaced by a new angle, not padded.
- The same product may appear again under a different angle. Angles to rotate:
  new releases by series · character collections ("every Luffy figure") · price tiers ("under $30") ·
  high vs low ("$25 vs $150", same character) · this month's releases calendar · Ichiban Kuji prize breakdown ·
  restocks · used/prize bargains · "which would you buy?" comparisons.
- Reuse rules: same product + same format at most once per 7 days (`ledger.py check-product <id> <format>`);
  never repeat an exact product set (`ledger.py check-combo`). Avoid the same series + format back to back.

## Facts and prices — no guessing
- Every product needs: exact official name, maker, price, release month, source_url. Missing any → drop the product.
- Cross-check price and release date against a second source when possible; if they disagree, use the manufacturer and note it.
- Label price type on the image footer, short and natural: "Japan retail price", "Used price at Mandarake" — no "checked <date>". Never mix JP and overseas prices in one grid unless labelled per item.
- Prices exclude shipping/tax unless stated. Record price_checked date.
- Never invent products, never use AI-generated product images.

## Images
- Allowed image_license values: own-photo, press-permitted, licensed-api, official (maker image), retailer (store image).
- official / retailer require `credit` in the data (e.g. "Good Smile Company", "AmiAmi") for our records. It is not shown on the image or in the caption.
- Not allowed: fan photos, MyFigureCollection user photos, watermarked images, AI images.
- If a rights holder asks for removal → delete the post immediately and log it in ledger/posts.csv notes.

## Caption style
- Line 1: hook that matches the image title (e.g. "6 new One Piece figures dropping in March 👀").
- Short bullet list: number · name · price · release.
- Call to action: save / share / "which one are you getting?".
- No "Images: … Prices: … checked …" line in captions (reads robotic). No credits on the image either (owner decision) — keep `credit` in the data/ledger only; mention price type naturally only when it matters (e.g. "listed at Mandarake", "mail-order only").
- "Fan-run · not affiliated with any brand." is in the bio; do not repeat it every post.
- Exactly 5 hashtags max (Instagram's limit): #animefigures (or #animemerch for non-figure goods) + 4 specific tags
  (series, character, line/maker, kuji…). No generic filler tags.
- Max 2,200 characters. No links in captions.

## Post formats (make the news type obvious at a glance)
Every post sets `format` + `facts` in its JSON (render.py draws a stamp and a key-facts bar):
| format | stamp (default / custom) | use for | facts (2–4) |
|---|---|---|---|
| lineup | NEW LINEUP / "2027 LINEUP" | newly announced items | Release, Price range, New items |
| preorder | PREORDERS OPEN | preorders open now | Deadline, Release, Price |
| kuji | ICHIBAN KUJI | Ichiban Kuji news | Starts, Price (per draw), Where, Prizes |
| restock | BACK IN STOCK | restocks / re-releases | Release, Price, Where |
| budget | e.g. "ALL UNDER ¥3,000" | used/second-hand bargains, mostly prize figures — NOT new releases | Price range (used), Shop, Type (prize figure) |
| list | COLLECTION | character / series overviews | Items, Price range, Lines |
- `stamp` = plain words saying what happened. `kicker` = short context ("Just announced", "MegaHouse Look Up").
- kuji items: `prize` (A, B… or "Last One"), `label` (character), `sub` (line · size). No per-item price.
- budget posts: items are auto-sorted cheapest first; add `fx: {"jpy_per_usd": <today's rate, rounded>, "date": "<YYYY-MM-DD>"}`
  from a quick rate lookup so each price shows "≈ $xx". Never guess the rate; omit fx if you can't look it up.
- New releases always go to drops (lineup/preorder), even when they are cheap — say "all under ¥5,000" in the kicker instead.
- Used prices: label as "Used price at <shop>, checked <date>" (footer) and use "from ¥…" when listings vary.
- Only state facts you verified (don't write "PREORDERS OPEN" unless preorders are confirmed open).

## Output = Reel
- Every post is published as an Instagram Reel: `python reel.py <post.json> media/<date>/post-<n>.mp4 --still media/<date>/post-<n>.png`
  (3 s seamless loop, native 1080x1920 layout clear of the Reels UI: products float + light sweep, always fully readable). Keep the PNG too.
- Buffer: video asset = the mp4 raw URL, metadata.instagram {type: reel, shouldShareToFeed: true}, schedulingType per slot: posts 1–3 (20:00/21:30/23:00) notification (owner adds trending audio in the Instagram app), posts 4–10 automatic — see merch-daily step 6.

## Design
- render.py templates only (Tokyo night neon: navy background, pink=drops, cyan=value, yellow=discover).
- Visual priority: product image > price > product name. Products are shown as background-removed cut-outs.
- Layouts: 2 columns — 4 items (2x2) or 6 items (2x3) for any post whose point is showing the products.
  9 items (3x3) only for overview/list posts (`"purpose": "overview"`), never for product showcases.
  More than 6 products to show → carousel of several 4/6 images instead of one crowded image.
- No per-item dates. Put the shared timing in the kicker ("March 2027 preorders"). Use the optional per-item
  `badge` only when it matters for that item (e.g. "Restock", "Limited", "Mar 2027" when items differ).
- When every item has the same price (e.g. Ichiban Kuji ¥850 per draw), put the price once in the kicker/title and use the item's price field for what differs (prize letter, size), not the same price six times.
- Prefer product images on a plain white/light background (maker studio shots) so the cut-out is clean.
