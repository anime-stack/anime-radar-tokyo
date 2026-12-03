# Anime Radar Tokyo — automation repo

Instagram @anime.radar.tokyo (English anime-merch media). Claude makes posts every morning and saves them as Buffer drafts; the owner reviews and schedules them in the Buffer app. Never publish directly.

- Rules: `.claude/skills/merch-rules/SKILL.md`
- Daily procedure: `.claude/skills/merch-daily/SKILL.md`
- Renderer: `render.py`/`reel.py` · Product pool: `pool.py` (`ledger/products.csv`, `pool/img`) · Post ledger: `ledger.py` · Sources: `sources.yaml`
- Pool research: `.claude/skills/merch-research/SKILL.md` (Mon/Thu or when the pool is short)
- Finished images live in `media/<date>/` on `main` (their raw URLs are what Buffer fetches) — never delete images of posts that may still be in Buffer.
- Push straight to `main`; this repo has no review branch flow.
- The owner speaks Japanese: write `reports/*.md` in Japanese, captions in English.
