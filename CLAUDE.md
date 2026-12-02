# Anime Radar Tokyo — automation repo

Instagram @anime.radar.tokyo (English anime-merch media). Claude makes posts every morning and saves them as Buffer drafts; the owner reviews and schedules them in the Buffer app. Never publish directly.

- Rules: `.claude/skills/merch-rules/SKILL.md`
- Daily procedure: `.claude/skills/merch-daily/SKILL.md`
- Renderer: `render.py` · Ledger: `ledger.py` (`ledger/*.csv`) · Sources: `sources.yaml`
- Finished images live in `media/<date>/` on `main` (their raw URLs are what Buffer fetches) — never delete images of posts that may still be in Buffer.
- Push straight to `main`; this repo has no review branch flow.
- The owner speaks Japanese: write `reports/*.md` in Japanese, captions in English.
