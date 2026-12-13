# Source gotchas, fetcher conventions, Reddit at home

Moved verbatim from CLAUDE.md on 2026-12-13. Read the part for the source you are touching.

**Source gotchas worth knowing before you touch them:**
- **LinkedIn** (`linkedin_fetcher.py`) — logged-out `jobs-guest` endpoints. Its URL filters
  (`f_JT` job type, `f_WT` remote) are **unreliable and non-deterministic**: the same query can
  honour them one minute and silently serve full-time results the next (measured: one probe
  returned exactly the full-time result set). So the "Employment type" criteria line is folded
  into `raw_text` and `FT_RE` does the real filtering — expect most of every run to gate out as
  full-time, and never trust the filters. Cards lack the contract/hours text, so a job is only
  ingested after its description is detail-fetched (capped per run; the rest roll to the next
  run inside the 24h window). Every URL is canonicalised to `linkedin.com/jobs/view/<id>`
  (`canonical_job_url`) because cards use country subdomains + slugs and alert emails use
  `/comm/` links — that canonical form is the shared dedup key between the scraper and the
  email path. On a 999/403 bot-wall it sets a 6h cooldown in `kv` and stops; retrying extends
  the block. **The email-alert path is the robust half** — if the scraper dies, it keeps working.
  Verified 2026-08-06: those saved-search alerts are **already arriving daily** in Or's Gmail with
  on-target $100–150/hr CV leads. Live since then — one pass on 2026-09-06 pulled 23 leads.
- **LinkedIn Easy Apply** — `f_AL=true` **is** honoured (measured: only 3/10 job ids overlapped the
  unfiltered baseline), unlike `f_JT`, which is ignored outright (10/10 identical, and every detail
  page said "Employment type: Full-time"). Easy Apply is **not detectable per-job** logged-out:
  every guest detail page carries the same `apply-link-offsite…contextual-sign-in-modal` markers,
  with no `applyUrl` and no "Easy Apply" string — that's sign-in chrome, not a job signal. So the
  flag comes from *which query found the job* (source label `linkedin/easyapply`), never from
  parsing the page. Expect most of this pass to gate out as full-time; that is correct.
- **Email charsets** (`email_fetcher._decode_bytes`) — Hebrew senders label mail `iso-8859-8-i`,
  which is *not* a Python codec (the `-i`/`-e` suffix is RFC 1556 bidi direction over plain
  `iso-8859-8`). `codecs.lookup` raises `LookupError` before decoding, so `errors="replace"` does
  **not** catch it. Decode mail bytes only through `_decode_bytes`, never `.decode(charset)` —
  an unguarded call took the whole email pass down for ~12h (fixed 2026-09-06), and because
  `From` is decoded *before* `_source_for()`, any junk mail in the inbox could do it.
- **`STRONG_DOMAIN_SOURCES`** (`arbeitnow`, `mercor`) — broad boards whose descriptions all say
  "AI"/"machine learning" in the company blurb. The gate matches `STRONG_DOMAIN_RE` against the
  **header only** (text before the first blank line: title / type / rate). Full-text matching passed
  785 of 880 arbeitnow listings and burned the cloud's ~50/day scoring budget (2026-10-21).
- **Mercor** (`mercor_fetcher.py`) — public `listings-explore-page` JSON; drops listings whose
  `eligibleLocation` excludes Israel. `Hours/wk: N` in `raw_text` lets the ≥35 rule gate full-time.
- **F5Bot** (`email_fetcher._parse_f5bot`) — keyword-alert mails split into one lead per hit,
  canonical Reddit permalinks (shared dedup key with `reddit_fetcher`) labelled `r/<sub>`, HN as
  `hn`. Only hits whose own snippet matches `ENGAGE_RE` are kept. Built against a synthetic mail.
  Verify it against the first real one; the sign-up is Or's, and the keywords are in `PROJECT_STATUS.md`.
- **Reddit's own RSS is dead since 2026-11-17 19:50 IL** (every feed: 404 + empty Atom body;
  `.json` 403; the HTML listing is a JS shell). All sub feeds now come from **Arctic Shift**
  (`reddit_fetcher.ARCTIC_URL`, free keyless archive, posts minutes old, JSON with bodies, same
  permalinks so dedup holds). It needs a `subreddit` on every query, so there is no sitewide
  search. It is a volunteer service: keep the slow pace (one request per 40 s), expect the odd
  422, and if it dies the only routes left are F5Bot mail or an approved Reddit API app (both
  need Or). `_parse_feed` (Atom) is kept but unused for subs; `_parse_posts` reads the JSON.
  Adding a sub is cheap now, but measure it first: of ~75 candidates scanned 2026-11-17 only
  r/gameDevClassifieds (2.75 gate-passing posts/day) and r/RemoteJobs (1.5) mattered; big
  communities (r/startups, r/smallbusiness, r/vibecoding) gave 0.
- **Reddit sitewide search is 403 keyless since 2026-11-10** (www, old, `.json`, per-sub
  `restrict_sr` — all probed). It ran dead for 6 days unnoticed while being 30% of leads >=6.
  The subs its good hits came from (`REDDIT_SEARCH_SUBS`, 23 since 2026-11-17) are read directly, keep the
  `r/search` label, and are cut to title `hiring|task|paid` + a domain term *before* ingest
  (r/jobboardsearch alone posts ~1,350/day). The queries below run only with
  `REDDIT_CLIENT_ID/SECRET` (app-only OAuth, `_oauth_token`). A feed failing 30 times in a
  row raises so `run_job_safe` alerts.
- **Discourse forums** (`discourse_fetcher.py`, 2026-12-08) — job categories of tool communities
  (Make "Hire Help", n8n Jobs, OpenCV, image.sc, Bubble, PyTorch, ROS) as `discourse/<label>`,
  from the open `/c/<slug>/<id>.json` + `/t/<id>.json`. Cursor per feed in kv `discourse_<label>`
  (highest topic id). Low volume (a few asks a week), almost no competition. n8n marks every
  Jobs topic `closed`; that is not a signal. The client-ask categories use the loose gate, the
  mixed ones are in `INTENT_REQUIRED_SOURCES` with `HIRE_INTENT_RE`. It runs in the home loop
  and the cloud skips it while the home heartbeat is fresh, like Reddit.
- **Web search** (`websearch_fetcher.py`, live 2026-12-09) — Tavily API (1,000 free
  searches/month, no card; the only free search API left) for LinkedIn posts (`linkedin/post`)
  and Facebook group posts (`facebook/search`). First batch: 92 posts, 13 pushed, 12 real asks.
  No-op without `TAVILY_API_KEY`. 4 queries per cloud pass, daily cap in kv `websearch_day`.
  `lead_from` keeps a result only with DOMAIN + an intent word (the gate alone is too loose for
  search results). The API gives no date and its `time_range` is loose: a LinkedIn post is dated
  from its activity id (`id >> 22` = ms epoch) and dropped after 10 days; a Facebook post's age
  is unknown unless the snippet shows "5w ·".
- **Groq** (2026-12-09) — free, per model: 1,000 req/day, 8K tokens/min, ~2,100 tokens a lead.
  Three models in `LLM_PROVIDERS`, each with `min_gap` 17 s; `_score_via_providers` waits for
  the soonest paced provider instead of dropping the lead. Check Groq's deprecations page when
  a model starts failing (llama-3.3-70b left the free plan in 2026-08). Re-scoring the 7B
  model's 3-5 leads on Groq found nothing (45 tried); its lows are right.
- **Ollama can lose its models** (2026-12-09: `ollama list` empty after an update, 145 leads
  unscored). `ollama pull qwen2.5:7b` restores it. The home loop runs `scoring_watch` now.
- **Silent boards alert** — most fetchers catch their own errors and return `[]`. `main._watched`
  raises after 8 empty runs in a row (aijobs was a 403 for three months unnoticed; it is off now).
- **Reddit sitewide search** (`reddit_fetcher.fetch_search`) — plain keyword queries rank
  semantically and return career-advice threads and seeker self-promos (measured: 14/20 passed
  the gate, 0 real). Queries anchor on `title:(hiring OR task)` instead. `search.rss` also mixes
  *subreddit* hits in with post hits, so `_parse_feed` keeps only `/comments/` permalinks.

**Fetchers (`fetchers/`).** Each module exposes a `fetch()` returning `list[Lead]` (a few take
`conn` for cursor/state). The `source` string convention is load-bearing: `prefilter` and
`notifier` split on `/` to get the root (`r/forhire` → `r`, `facebook/<group>` → `facebook`), and
several `config.py` sets key off it (`DOMAIN_REQUIRED_SOURCES`, `INTENT_REQUIRED_SOURCES`,
`FT_DEFAULT_SOURCES`, `GATE_BYPASS_SOURCES`). Keep source labels consistent with those sets when
adding or renaming a fetcher. Sources fall back gracefully (e.g. `reddit_fetcher` reads Arctic
Shift when no API creds are set).

**Reddit runs from home as a trickle (2026-11-04).** Reddit is the top source (47 of ~80
leads >=6 in 30 days, 32 of them from sitewide search). Anonymous Reddit allows about one
request per 10-20 s window from *any* IP, home included (`x-ratelimit-remaining: 0` after a
single call), so the cloud's 19-feed bursts mostly collected 429s. `reddit_loop.pyw` (Startup
folder, log `reddit_loop.log`) reads ONE feed every 40 s (`REDDIT_TRICKLE_SECONDS`), rotating
`SUBREDDITS` + `REDDIT_SEARCH_SUBS` through Arctic Shift since 2026-11-17
(cursor in kv `reddit_trickle_i`; a 429 waits out `x-ratelimit-reset` without advancing it), so
each feed is checked every ~26 min (39 feeds: 16 subs + 23 search-subs). It sets the repo variable `REDDIT_HOME_AT` every 20 min;
`leadagent.yml` skips `reddit,reddit_search` while that is < 2h old, so the cloud takes Reddit
back by itself if the PC is off. `reddit_trickle` is a loop-only job, never in a `--once` pass.

**The home loop does more than Reddit** (`reddit_loop.pyw`, all loop-only jobs): `cloud_sync`,
`agency_mail`, `email_fb` (Facebook notification mail every 5 min; the cloud sets
`EMAIL_SKIP_SOURCES=facebook` while the heartbeat is fresh; a dropped Gmail connection is
logged, not alerted) and `wa_rate` (every 6 h, in a thread). It stops while the PC sleeps
(seen 2026-11-18 09:17-09:54) and the cloud only takes over after 2 h.

**r/jobboardsearch and Telegram (2026-12-13).** Subs in `REDDIT_TITLE_DOMAIN_SUBS` need the domain term in the title and no `Type: Full-time` field (`_title_filtered`). Telegram is in `INTENT_REQUIRED_ROOTS` (domain AND engage, incl. Russian). Both cut LLM calls ~35% with no real lead lost (replay in `docs/session_log.md`).
