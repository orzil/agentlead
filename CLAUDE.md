# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**AgentLead** is a zero-cost lead-generation agent for a freelance AI engineer (Or) based in
Israel. It polls ~16 families of free sources for freelance/contract gigs in computer vision,
OCR, image processing, ML, algorithms, data viz, AI-integrated web, and AI agents/bots/
automations for businesses (Or, 2026-11-21: "not classic but I could do the job"), filters noise with a
regex gate + free-tier LLM scoring (1–10), pushes strong leads to Telegram, and can auto-reply
on Reddit — the only remaining channel with a legitimate posting API.

It runs on **GitHub Actions** (repo `orzil/agentlead`, **public** — flipped 2026-08-06 for free
minutes, so *nothing* containing lead data may be committed or printed to a workflow log):
`leadagent.yml` 7×/day incl. 4 overnight passes, `fbnight.yml` every 15 min 20:00–08:00 IL,
`morning.yml` at 07:25 IL, `fbgroups.yml` weekly. `leads.db` lives in the Actions cache, never
in git — and never in a plain artifact: a public repo's artifacts are downloadable by anyone
signed in. `fbnight.yml` uploads only `leads.db.enc` (AES, key `DB_EXPORT_KEY` in the repo
secrets and Or's `.env`), which `sync_cloud.py` decrypts to bring cloud leads home. Anything that touches Facebook or a search engine **must run in the cloud** — see the
IP rules below.

**The cloud pass is timing-constrained, and the order of `JOBS` decides what survives.** On a
GitHub IP `reddit` costs 13–17 min (Reddit 429s nearly every sub; the 20s/40s backoff fires ~11
of 13 times) and `linkedin` another 5–7, while the ~15 jobs after it cost ~7 min combined. At
`timeout-minutes: 30` two of every three runs were cancelled mid-pass and lost that entire cheap
tail (measured 2026-08-13); it is 50 now. Since 2026-10-23 `linkedin`, `reddit` and
`reddit_search` run **last** among the fetchers, so the cheap sources push ~26 min sooner and
survive a cancelled run. If you add a slow fetcher, put it with them, or split the pass with
`--only`/`--skip`.

**Scoring is a hybrid** (`scorer.py`). With `GEMINI_RESERVE_FOR_PITCH=1` (the default) the
order is **local Ollama** (`qwen2.5:7b`) first, then Gemini, then OpenRouter/Groq/Cerebras; on a
cloud runner Ollama is refused at once, so the cloud order is Gemini, then the providers. Measured 2026-08-06: that quota is ~20 requests/day
on Or's key and behaves project-wide, so Ollama does most of the volume. An Ollama error other than a refused connection pauses it 10 min only:
until 2026-12-04 one 500 switched it off for the life of `fb_bell` and the home loop, and
Facebook leads were stored unscored once OpenRouter's daily limit ran out. A per-day 429 short-
circuits rather than retrying — retrying it cost ~70s per lead and never succeeded.
`score_lead` ends with deterministic guards, because the 7B model does not follow nuanced
rules: `enforce_full_time` and `enforce_advice` cap scores, and `enforce_client_ask` floors a
short direct-channel "who can build me an AI agent/bot/CV thing" ask at 6 (2026-11-21). Or's
one-line Facebook example had scored 2 for "no budget, vague scope". Since 2026-11-24 that
includes a business owner paying for 1:1 lessons or setup of an AI tool ("מורה פרטי לקלוד",
"Claude expert to implement it in my business"); Or wants those. A Hebrew prefix glued to a
Latin word ("בClaude") defeats `\b`, so use lookarounds there.
**Before any push, `confirm_client` asks one narrow question** (2026-12-01): is the author a
buyer, employer, seller or other, and is the work engineering. Gemini first (a handful of
calls a day), then OpenRouter, then Ollama; seller caps at 2, employer/other at 4,
non-engineering buyer at 3, and no answer leaves the score alone. Its first week it cut
pushes from 6.9 to 2.7 a day; ~44 of 50 caps were right and ~5 were real leads, so three
deterministic overrides follow the answer (2026-12-08): a hiring title with
freelance/contract/part-time is a buyer, a "lacking a supplier" post is a buyer, and a bell
snippet with a visible ask is not capped as a seller. **A drop in pushes after this check is
mostly garbage removed, not leads lost. Do not loosen it globally.** The 7B scorer had pushed
~17 self-offers, ~15 product launches and ~7 non-engineering jobs in 30 days despite the
rubric. There is no freshness bonus any more, only the age penalty.

**Hard constraint: everything must stay free-tier.** No paid APIs, no VPS, no Apify. Scoring is
Gemini free tier (or local Ollama); notifications are a Telegram bot; most sources are public
endpoints, RSS, or alert emails read over Gmail IMAP. Never introduce a paid dependency.

`README.md` is the user-facing setup guide. `PROJECT_STATUS.md` is the running session log and
open-items list — **read it at the start of a session and update it at the end** (it tracks
things like the Freelancer.com trial decision and the queue of unprobed Facebook groups).

## Commands

Always run with `python -X utf8` on Windows — Hebrew posts break the default console encoding.
`run.bat` already does this.

```
python -X utf8 main.py                       # run forever: poll loop + daily digest at 18:00
python -X utf8 main.py --once                # single pass of every fetcher, then print stats
python -X utf8 main.py --stats               # DB counts by status/source + top scored
python -X utf8 main.py --test-telegram       # verify Telegram credentials
python -X utf8 main.py --score-test "text"   # score one post and print the LeadScore
python -X utf8 main.py --score-backlog [N]   # score up to N (default 300) stored-unscored leads
python -X utf8 main.py --regate              # re-run the (stricter) keyword gate over candidates
python -X utf8 main.py --export-html leads.html --min-score 8   # filterable dashboard
python -X utf8 main.py --export-csv leads.csv --min-score 8     # UTF-8-BOM CSV (Excel Hebrew)
python -X utf8 main.py --morning-report --hours 14 --notify     # night's leads as a md table
python -X utf8 main.py --once --only aijobs,telegram            # partial pass (also --skip)
python -X utf8 main.py --reply-test 541      # dry-run a drafted reply for lead 541
python -X utf8 main.py --replies             # list pending/failed/sent auto-replies
python -X utf8 main.py --approve-reply 3     # approve+send one reply (or 'all')
python -X utf8 probe_fb_groups.py --write    # probe unresolved FB group slugs public/private
python -X utf8 discover_whatsapp_groups.py --search --write   # find joinable WhatsApp groups
python -X utf8 discover_fb_groups.py --write # FB group join list (add --search/--probe in CLOUD)
python -X utf8 sync_cloud.py                 # pull + decrypt the newest cloud leads.db.enc, merge
python -X utf8 main.py --wa-pass             # one WhatsApp phone pass (what wa_loop runs)
python -X utf8 main.py --only reddit_trickle,cloud_sync,agency_mail,email_fb,wa_rate,feedback,discourse,held_report,scoring_watch   # home loop (what reddit_loop.pyw runs)
python -X utf8 wa_night.py --rate-home       # rate the cloud's unrated WhatsApp group names with local Ollama
python -X utf8 wa_phone.py --wifi-setup      # cable plugged in: enable the Wi-Fi adb fallback
python -X utf8 wa_phone.py --add-targets f.txt  # queue vetted invite links (name | url) ahead of the hunt list
pythonw -X utf8 fb_bell.py                   # Facebook bell receiver for fb_bell_ext/ (127.0.0.1:8765, log fb_bell.log)
python -X utf8 fb_bell.py --stats            # what the bell reader caught
```

**Never run `--search` or `--probe` (Facebook or DuckDuckGo) from Or's machine.** A Facebook
throttle on his home IP surfaces as a login/checkpoint wall on *his account*, and DDG challenges
the IP (HTTP 202) after a handful of queries — both measured. Trigger the cloud instead:
`gh workflow run "Facebook group discovery" --repo orzil/agentlead`.

No test suite, linter, or build step exists — this is a script-run project. `pip install -r
requirements.txt` to set up (`rapidfuzz` and `praw` degrade gracefully if missing; `playwright`
only needed for the Facebook scraper).

## Architecture

**Pipeline (the spine).** Every fetched post is a `Lead` (`models.py`) and flows through
`pipeline.ingest()`:

```
dedup (URL hash + fuzzy text vs last 7 days)  →  prefilter.classify()  →  scorer.score_lead()  →  route
```

- **`db.py`** — SQLite (`leads.db`). `insert_lead()` does the dedup: exact `url_hash`, then
  `rapidfuzz` token-set similarity ≥ `DEDUP_SIMILARITY` (90) against recent rows; a fuzzy dup
  appends its URL to `extra_urls` instead of inserting. Also holds `seen_emails`, a `kv` cursor
  store (last-digest-date, per-job error throttle), and the `replies` queue.
- **`prefilter.py`** — cheap regex classifier that runs **before** any LLM call so obvious noise
  never costs a Gemini request. Returns a reason string (`pass`, `partnership`, or a `gate_*`
  kill reason stored in `reasoning` for tuning). **Order is deliberate**: poster identity
  (seeker) and the ask (community/noise) trump engagement model (full-time/partnership), which
  trumps topic. Per-source rules matter — see the source-behavior sets in `config.py`.
- **`scorer.py`** — LLM scoring against a fixed `SYSTEM_PROMPT` rubric, returning a structured
  `LeadScore`. Gemini path self-throttles to 1 call / 6.5s (`_MIN_SECONDS_BETWEEN_CALLS`) to
  stay under the free-tier ~10 req/min, discovers an available model from
  `GEMINI_MODEL_PREFERENCE`, and retries 429/500/503. `generate()` is the generic Gemini helper
  reused by `replier.py`. Returns `None` when no backend is configured → lead is stored unscored
  for a later `--score-backlog` pass.
- **Routing thresholds** (`config.py`, env-overridable): score ≥ `PUSH_THRESHOLD` (6) → instant
  Telegram push (+ optional pitch draft + auto-reply consideration); ≥ `DIGEST_THRESHOLD` (6) →
  daily digest at `DIGEST_HOUR`; below → stored in DB only.

**Scheduler.** `main.py` `run_forever()` is a single-thread loop over the `JOBS` list (name,
interval seconds, fn) at the bottom of `main.py` — that list is where poll cadence lives. Each
job is wrapped in `run_job_safe()`, which logs exceptions and self-reports to Telegram (throttled
to one alert per job per 6h via the `kv` store). Add a new source by writing a fetcher and adding
one job tuple.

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

**Facebook group discovery runs at night, in many small cloud runs.**
`.github/workflows/fbnight.yml` is scheduled every 15 min from 20:00–08:00 Israel (GitHub
actually fires it only 3–5 times a day, measured 2026-12-08). The cadence *is* the
design: DuckDuckGo challenges an IP after ~1 query and Facebook throttles after a handful of group
loads, but **every GitHub run gets a fresh IP**, so ~20 small runs beat one long one that would be
walled in minutes. Cursors in `discover_fb_groups.py` carry state between runs. Per run: 2 DDG
queries, 2 probes, 4 smoke-scrapes. `FB_REGIONS` must stay **empty** there — the value `IL,US,EU`
used by `leadagent.yml` would silently discard every new AU/CA/GLOBAL group.

**Group promotion is name-first, verified by scraping.** A discovered group enters the scrape
rotation on its NAME alone (`relevance >= 2`, scored from DDG result titles — no Facebook request),
then the smoke-scrape proves it is public, counts how many posts survive `prefilter.classify()`,
and demotes it after two zero-yield visits. Requiring a successful probe first was tried and was a
no-op: the runner is throttled after ~2 probes, so nothing ever reached `status='public'`. Probing
and scraping are the same action against the same scarce budget — don't spend it twice.

**The scrape pool is config ∪ promoted** (`facebook_public_fetcher._group_pool`). Before
2026-08-08 the fetcher read `config.FACEBOOK_GROUPS` only, which made all discovery decorative.

**Client-side, not developer-side.** The query set targets who *posts the work*: founders, SaaS
and agency owners, "looking for a developer", "need an app built" — across US/UK/CA/AU/NZ/IE/ZA/SG/
UAE. Names like "Developers Group" are in `FB_NOISE_RE`. This came from measurement: Israel's
"דרושים" (wanted) groups produced all 10 good leads while US/UK developer communities produced 0
from 44 posts. The variable was never the country.

**Discovery scripts (not fetchers).** `probe_fb_groups.py` (re-probes slugs already in config),
`discover_fb_groups.py` (finds groups *not* in config → `facebook_groups` table +
`facebook_groups.md`), and `discover_whatsapp_groups.py` (joinable WhatsApp invite links →
`whatsapp_groups` table + `whatsapp_groups.md`) produce lists for the *user* to act on; they never
enter the lead pipeline. `discover_fb_groups.py` splits its output by privacy: **public** groups
graduate into `FACEBOOK_GROUPS` and get scraped logged-out; **private** ones become a ranked join
list the user acts on by hand — the agent never sends a join request. Two surfaces, both measured
2026-08-06: DB-mining is free but yields **0** for Facebook (all 17 slugs in 6,794 stored posts
were already known — the opposite of WhatsApp, where invite links get shared constantly), and
DuckDuckGo is the **only** engine still returning organic results (Bing/Startpage/Mojeek
captcha-walled, Brave 429). WhatsApp has no logged-out read surface, so discovery only finds the doors.

**WhatsApp joining + reading (`wa_phone.py`, 2026-10-18)** drives the **official app** on a
dedicated phone (second SIM, Galaxy S9, Hebrew UI) over USB with `adb` — `am start` an invite
link, `uiautomator dump`, tap. **Never a linked device** (neonize/Baileys/WhatsApp Web were
removed: that is the surface Meta bans for automation — Or's rule). Load-bearing rails: it never
types; it only opens groups it joined itself (`title_on_phone` allowlist — the phone also holds
Or's other chats); ≤1 join per pass, 09–21 IL, `WA_JOIN_DAILY_CAP` (6)/day, best groups first
(`_priority`: freelance/AI before general job boards), get-rich sheets skipped (`SCAM_RE`); a ban
or re-verify screen sets kv `wa_phone_killed` and every later pass stops until
`wa_phone.py --unkill`. It is **local only** and runs from `wa_loop.py` (Startup-folder shortcut,
every 2h) because Task Scheduler is access-denied on this account. Group messages flow through
the normal pipeline; a domain **question** (`prefilter` verdict `question`, `QUESTION_RE` minus
`LEARNER_RE` and `QUESTION_BLOCK_RE` (event/hiring/article announcements), ≤600 chars, WhatsApp only) is scored by `scorer.score_question` and pushed as ❓. Keep the
phone's screen lock at None and the S9's screen asleep between passes (AMOLED burn-in).
UI facts that cost a day to find: the unread badge's count is in **`content-desc`**, not `text`;
the group sender id is `name_in_group_tv`.
**Reading is a timestamp diff (2026-10-24).** Each joined group has a watermark (`last_msg_at`):
the list walk (from a force-stopped WhatsApp, which always starts at the top) opens only groups whose
row time is newer than it, stops once rows are older than every listed group's watermark, opens each
picked group by its **invite link** (a member lands in the chat; row tap is the fallback), and
`read_chat` scrolls up from the bottom only until it reaches the watermark. Message identity is
`wa_msg_key` (group + minute + text start), shared with `wa_notify.py`, which first reads WhatsApp's
notifications through `dumpsys notification --noredact` (full text, exact ms time, last 7 per group,
unmuted groups only; opening the app clears them). The sender and number sit in the row
(`name_in_group_tv` / `secondary_name_in_group_tv`), one level above the text block.
An approved join request shows no invite sheet; it is detected when its name appears in the chat list
or in a notification. Groups that are >=90% full-time cards over 7 days stop being opened
(`WA_AUTOSKIP_*`).
**Work groups only (Or, 2026-12-06).** 270 joined groups sent ~500 messages a day and gave
~13 leads >=6 in 7 weeks, none confirmed good. So: a joined group with 20+ messages in 30
days and no lead >=6 (or good/applied tap) is not opened (`WA_NOLEAD_*`, ~54 groups), unless
its name is freelance/project work; only `wa_night.work_group` names (freelance/project
wording, or an Israeli business-owner/founder group) are selected or pass the join sheet;
the night drops the cv slice; and ❓ question pushes are off (`QUESTION_PUSH=0`, they were
chat noise). Questions are still scored and stored as `question_low`.
**Never run `--wa-pass` by hand while `wa_loop` is running one.** `dump()` pkills uiautomator on
retry, so two passes kill each other's dumps (exit 137). Check for a running `--wa-pass` process
first. The link is USB first, then the Wi-Fi address in the gitignored `.adb_wifi`. A phone
reboot loses it, so re-run `--wifi-setup`. `could not get idle state` that survives a relaunch
is cleared only by `am force-stop` (2026-10-21), so `dump()`'s last retry does that. Invite links pasted inside groups are queued
(`found_via='in_group'`) and vetted on the join sheet; `whatsapp_tried.txt` (codes only) tells the
cloud hunt which groups the phone already tried. `--join-all on` bursts joins (Or's call), re-armed by any
untried target. **Join pace (2026-10-25):** up to ~47/day spread 08:00-22:30 IL - random 10-18 min gaps,
a 30-60 min break every 8-12 joins, a 42-50 daily cap, <=12 invite sheets/hour, a 20-60 s pause after a
skipped sheet, a short chat visit after each join. A "try again later" screen (`THROTTLE_TEXT_RE`) stops
joins 24h and halves the cap for 2 days. `wa_loop` sleeps until `next_join_at()`; never back to a fixed
5-min poll. Each joined group's description is read once for sister-group links. Joined groups
matching `WA_SKIP_GROUP_RE` are not read (full-time feeds); job cards there gate as full-time and
are dropped (full-time posts no longer become outbound prospects: `OUTBOUND_FULLTIME=0`, 2026-10-22). The phone pass also runs the local outbound batch
(the gitignored `agencies_il.jsonl` drip). `wa_night --focus client` hunts
client/work-passing groups and hub pages, and promotes Telegram channels into `telegram_found.txt`.
**Relevance over volume (2026-10-23):** 43 joined job-board groups gave 0 leads. So the night
runs `--focus auto` (slices rotate client/all/client/cv), linktr.ee/lu.ma/meetup hub pages seen
anywhere are queued for `surf_dirs`, the LLM rubric scores full-time job boards **0**, and
`select_top` keeps only LLM 2-3 (bump `LLM_RUBRIC_VER` after editing `_LLM_SYSTEM` so the pool
is re-rated). On the phone, `_sheet_ok` checks **every** target's join sheet (job-board titles
without a freelance/buyer/CV word are skipped, no slot spent), a new night list re-arms
join-all (`WA_JOIN_ALL_AUTO`; a failure pause or `--join-all off` blocks that until `on`), and
invites pasted in work-passing groups jump to the tier-0 band.

**Outreach (`replier.py` + `notifier.py`).** Auto-reply is **Reddit only** — Facebook and LinkedIn
are deliberately excluded because automating the user's account risks a ban, and Freelancer.com was
dropped 2026-08-06 (bid floods, budgets below rate). Safety rails are load-bearing:
`REPLY_MODE=approve` by default (nothing sends without `--approve-reply`), one reply per lead ever
(UNIQUE on `replies.lead_id`), `REPLY_DAILY_CAP`/day, senders no-op when credentials are missing. `notifier.py` falls back to `outbox.log` when Telegram is unconfigured
so nothing is lost.

## Speed is a feature

Or competes for these leads: *"any time there is something relevant I want to know
about it, there is big competition and we need to be fast."* So `PUSH_THRESHOLD=6`
(a 7 used to wait for the daily digest while rivals replied), email polls every
5 min, Reddit 10, `cloud_sync` 20. The cloud scores and pushes **directly** now
that `OPENROUTER_API_KEY` is in its secrets — before that, cloud finds waited up
to 2h to come home. Don't slow these back down without a measured reason.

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

**WhatsApp group names are rated at home (2026-11-17).** The cloud's free LLMs mostly fail,
which left 618 names unrated and the night list empty. `wanight.yml` uploads the encrypted
`wa.db` as artifact `wadb-<run>` (2 days); `wa_night.rate_home` downloads it, rates unrated
names with local Ollama, and commits `whatsapp_rated.txt` (code + score, no lead data), which
the cloud applies with `apply_rated` (the file wins for its codes). Ollama is unreliable both
ways: the batch pass is too generous (a motorbike group scored 3), so every 2-3 gets a strict
single-name `_ollama_confirm`, which in turn drops some good Israeli AI/dev names unless a
`WA_FREELANCE/BUYER/CV_GROUP_RE` regex matches. The first batch was corrected by hand; later
batches are unaudited, so spot-check `whatsapp_top50.md` when joins look off.

**Israeli Facebook groups: the bell reader (2026-11-22).** Scraping is off (`FB_PUBLIC_ENABLED=0`,
Meta blocks GitHub IPs). Mail, phone push and desktop push never carry group posts (all
measured; per-group push offers only Highlights/Off). Only the in-app bell lists them, within
minutes, for the 30 groups set to "All posts" (`facebook_notify_list.md`).
`fb_bell_ext/` is an unpacked MV3 extension in Or's Facebook Chrome profile. It is the one
exception to "never automate his account", on Or's "test it", and it is read-only: it never
clicks, scrolls or calls Facebook APIs. It keeps one pinned facebook.com/notifications tab, where
Facebook pushes new entries live and a MutationObserver reads them. A reload every 30-45 min
(07:00-23:30, never while Or is on the tab) is the safety net. Any checkpoint, login or block
sign stops it for 3 days and alerts Telegram.
`fb_bell.py` receives on 127.0.0.1:8765 and makes each entry a `facebook/<group>` lead: post
URL plus the ~50-char snippet, through `pipeline.ingest`. Facts that cost time:
- `multi_permalinks` is a comma list, newest first; the snippet belongs to the first post.
  Facebook folds a group's new posts into ONE entry and updates it in place (same `notif_id`).
  So the dedup key is `notif_id` + post list. The other posts in a bundle have no text; they
  are only counted in the log. Bare-link pushes of them ran 11-24 to 12-01 and Or called
  every one irrelevant: never push a post without its text.
- The bell stops listing a group without warning (`cladue` went silent 2026-11-26 and a
  paid ask there was missed). That is why the feed reader exists.
- "has N new posts." entries have no text and are skipped.
- Some entries end "22m · 1 reaction · 9 comments".
- Entries up to 24 h old are ingested; the morning reload catches up the night, and URL dedup
  stops repeat pushes.
- Keep httpx logging off INFO: its URLs carry the API keys.
- A reload that fires right after the laptop wakes lands on Chrome's offline page. So every
  reload waits for the content script's `loaded` and retries at 1/2/4/8 min (2026-11-24).
- After an extension install or update, the old content script in the open tab is orphaned,
  so the bell tab is reloaded. Bump `version` in `fb_bell_ext/manifest.json` with every
  change: the extension reloads itself when the receiver's `GET /ext-version` is newer.

**Feed reader (0.3.x, 2026-12-01, Or approved).** The same extension keeps its own small
window (0.3.1; a background tab is hidden, so Chrome stops rendering it and Facebook gave 0-1
posts per visit). Chrome must run with `--disable-backgrounding-occluded-windows` (added to
the taskbar and desktop shortcuts 2026-12-03), or a covered window is hidden too; with it,
the first visit read 10 posts, `hidden=False`. A MINIMIZED window is hidden even with the
flag (2026-12-04: a whole day of `hidden=True`), so 0.3.2 parks the window at the right
screen edge and restores it whenever it finds it minimized (`reader_unminimized` heartbeat).
If `fb_bell.log` still shows `hidden=True`, Chrome was started without the flag, or the reader
tab is no longer the active tab of its window (0.3.4 re-selects it and logs
`reader_reactivated`; theory from 2026-12-09, unverified). `fb_bell.py` sends one Telegram
line after 30 daytime minutes of hidden visits. A daily "Held back yesterday" message
(`job_held_report`, home loop) lists leads scored 7+ and then capped by the author check. The window visits `config.FB_FEED_GROUPS` sorted newest first (`?sorting_setting=CHRONOLOGICAL`),
one group per 4-min tick, each group every `FB_FEED_GAP_MIN`+0-15 min, 07:00-23:30, never while
Or's focused tab is Facebook. The content script scrolls a few screens (its only non-reading
action) and returns post text, cut at "See more" (~120-450 chars), plus a permalink when one
is rendered (often not, until hover). Facebook keeps only ~5 posts' text in the DOM at a
time, so it collects after every scroll step. The embedded page JSON holds only the pinned
post. `fb_bell.py` keys posts by a hash of their opening text; a group's FIRST visit only
records what is there, so everything ingested later is new since the previous visit. A feed
post that expands an unpushed bell snippet re-runs `pipeline.process` on the full text, and a
bell entry the feed already had is skipped. Widen the group list only after a quiet week.
The receiver starts from the Startup shortcut `AgentLead FB bell.lnk`. When the page comes
back after more than 45 min dark inside 07:00-23:30, it sends one Telegram line. The bell
only covers groups set to "All posts".

**Git Bash heredocs eat backslashes.** A regex written to a file through `python - <<'EOF'`
lost its `\b` (became a literal backspace) and silently matched nothing. Edit code with the
Edit tool or a script file, never a heredoc.

## Feedback: one tap from the phone

Every lead/question push carries verdict buttons (good / applied / seeker / promo /
job-fulltime / not relevant); `callback_data` is `v:<word>:<url_hash prefix>`, so a lead
pushed by the cloud resolves in the home DB after `cloud_sync`. Or can also reply to a push
with one word (`good` / `applied` / `fulltime` / `old` / `spam` / `seeker` / `promo` /
`lowpay`), or `less`/`more` to retune the push threshold live. `feedback.py` maps a reply
back via the `lead_messages` table (which is why `notifier._send_raw` returns a
**message_id**, not a bool), records the verdict, and appends to `eval_cases.json`
(gitignored: it holds lead text). **`feedback` runs in the HOME loop**: Telegram gives each
update to one poller, and until 2026-12-01 that was the cloud, whose DB does not know the
home-pushed messages, so zero verdicts were ever recorded. `leadagent.yml` skips it while
the home heartbeat is fresh. **`test_gate.py` runs
those cases plus the built-in ones — run it after touching any gate rule.** It
tests both directions on purpose: a gate that rejects everything would score
100% on rejections alone.

## What the gate audit found (2026-08-10)

`audit_gate.py` re-scored 2,271 recent rejections blind to the gate's verdict —
the first real accuracy number this project has had:

| gate | checked | false negatives |
|---|---:|---:|
| `full_time` | 1,190 | **0.0%** |
| `offtopic` | 701 | **2.0%** ← the only real over-killer |
| everything else | ~380 | 0–4% |

So the gate is honest, and `offtopic` is where recall is lost — its keyword lists
are the thing to widen when leads seem thin (it missed YOLO/OpenCV until
2026-08-09). 14 leads were resurrected. Re-run the audit after changing gate
rules rather than guessing.

## config.py — the tuning surface

Nearly all behavior is data in `config.py`, loaded from `.env` via a minimal built-in loader
(`_load_env`, no python-dotenv dependency; env vars win over `.env`). Key regions:

- **Keyword gate regexes** — `_DOMAIN_*`/`_ENGAGE_*` (loose, recall-first), `STRONG_DOMAIN_RE`
  and `SPAM_RE` (kill design/typing/marketing gigs that only matched a weak `AI` tag), and the
  precision gates `FT_RE`/`FLEX_RE` (full-time detection with a flexibility counter-signal),
  `SEEKER_RE`, `COMMUNITY_RE`, `NOISE_RE`, `PARTNER_RE`/`BUDGET_SIGNAL_RE`. All are bilingual
  (English + Hebrew) — keep both languages in sync when editing.
- **Source-behavior sets** — which sources bypass the gate, require a domain match, require
  hiring intent, or are full-time by default. This is how one gate serves job boards, discussion
  communities, and pre-filtered email alerts differently.
- **`FACEBOOK_GROUPS`** — list of `{slug, name, public, region}`. `public` was verified by
  probing logged-out; `public: None` means unprobed (queue in `PROJECT_STATUS.md`). Public groups
  are scraped logged-out; private ones are covered only via notification emails.
- **`TELEGRAM_CHANNELS`**, **`EMAIL_SOURCES`** (sender-domain → source label), scoring rubric
  lives in `scorer.py::SYSTEM_PROMPT`.

## User preferences (encoded throughout — respect them)

1. **Paid freelance / contract / part-time / hourly only.** No full-time (35+ hrs/wk counts as
   full-time even when labeled otherwise). No unpaid/volunteer/community/data-collection asks.
   Equity/co-founder asks go to a separate low-priority `partnership` bucket, not the lead flow.
2. **Low competition matters** — marketplace bid-wars (20+ bids) are near-worthless; direct
   channels (Facebook/Telegram/Reddit DMs) are preferred. Freelancer.com is on trial/skepticism.
3. **Zero cost forever, and never automate the user's Facebook account** (logged-out scraping
   only). The single exception is `fb_bell_ext/` in his Chrome: the bell reader (Or,
   2026-11-22) and the group feed reader (Or, 2026-12-01). Both only read (the feed reader
   also scrolls); never click, type, join or post.
4. **Based in Israel — remote or on-site-in-Israel only.** Roles locked to another
   country/region with no remote-from-Israel option (US-only, US work authorization/citizenship
   required, LATAM-only, UK-only, on-site abroad) are gated out as `gate_location`; the LLM
   scorer also down-ranks them. Israel / EMEA / worldwide / remote-anywhere survive. Tune via
   `LOCATION_BLOCK_RE` / `LOCATION_OK_RE` in `config.py`.
