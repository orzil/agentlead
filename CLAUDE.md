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

**Scoring is a hybrid** (`scorer.py`): local Ollama (`qwen2.5:7b`) first at home, Gemini
first in the cloud, then OpenRouter/Groq/Cerebras. Deterministic guards follow the LLM
(`enforce_full_time`, `enforce_advice`, `enforce_client_ask`), and before any push
`confirm_client` asks who the author is (buyer/employer/seller/other). **A drop in pushes
after that check is mostly garbage removed: do not loosen it globally.** Details, numbers
and history: `docs/scoring.md`.

**Hard constraint: everything must stay free-tier.** No paid APIs, no VPS, no Apify. Scoring is
Gemini free tier (or local Ollama); notifications are a Telegram bot; most sources are public
endpoints, RSS, or alert emails read over Gmail IMAP. Never introduce a paid dependency.

`README.md` is the user-facing setup guide. `PROJECT_STATUS.md` is the short open-items list —
**read it at the start of a session and update it at the end**; the session history itself is
appended to `docs/session_log.md` (see Token hygiene below).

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

## Hard rules (details in the topic docs below)

- Public repo: never commit or print lead data; `leads.db` only in the Actions cache, cloud
  export only as `leads.db.enc`.
- Never run `--search`/`--probe` (Facebook or DuckDuckGo) from Or's machine: trigger the cloud.
- Never run `--wa-pass` by hand while `wa_loop` is running one (they kill each other's dumps).
- Never automate Or's Facebook account; the only exception is the read-only `fb_bell_ext/`.
  Bump `version` in `fb_bell_ext/manifest.json` with every change.
- WhatsApp only through the official app on the second phone, never a linked device.
- `FB_REGIONS` must stay empty in `fbnight.yml`.
- Slow fetchers (`linkedin`, `reddit`, `reddit_search`) stay LAST in `JOBS`.
- Decode mail bytes only via `email_fetcher._decode_bytes` (Hebrew `iso-8859-8-i`).
- Keep httpx logging off INFO: its URLs carry API keys.
- Run `test_gate.py` after touching any gate rule (3 failures pre-date 2026-12-13).
- Everything stays free-tier; never add a paid dependency.

## Topic docs: read only the one you are touching

| file | covers |
|---|---|
| `docs/scoring.md` | scorer order, quotas, guards, `confirm_client`, feedback buttons, gate audit |
| `docs/sources.md` | per-source gotchas (LinkedIn, email, Reddit/Arctic Shift, Discourse, Tavily, Groq, Ollama), fetcher conventions, Reddit home trickle, home loop |
| `docs/facebook.md` | FB group discovery (cloud), bell reader, feed reader extension |
| `docs/whatsapp.md` | `wa_phone.py` joining/reading, rails, night hunt, home rating |
| `docs/session_log.md` | all past sessions (grep it, never read it whole) |

## Token hygiene (Claude Code sessions here)

- Start of a session: read `PROJECT_STATUS.md` (short) and the tail of `docs/session_log.md`
  (`tail -80`). At the end: update Open items, append the session to `docs/session_log.md`.
- `config.py`, `wa_phone.py`, `wa_night.py`, `main.py`, `scorer.py` are 50-100 KB: grep for
  the symbol, then read with offset/limit. Never read them whole.
- `leads.db` is ~500 MB: query by `id` ranges (`idx_leads_fetched` exists), open it read-only
  (`file:leads.db?mode=ro`), and print counts or `substr(raw_text,1,150)`, not whole rows.
- Logs: `tail`/`grep` them, never cat. Use `/clear` between unrelated tasks.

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

**Fetchers (`fetchers/`).** Each module exposes a `fetch()` returning `list[Lead]` (a few take
`conn` for cursor/state). The `source` string convention is load-bearing: `prefilter` and
`notifier` split on `/` to get the root (`r/forhire` → `r`, `facebook/<group>` → `facebook`), and
several `config.py` sets key off it (`DOMAIN_REQUIRED_SOURCES`, `INTENT_REQUIRED_SOURCES`,
`FT_DEFAULT_SOURCES`, `GATE_BYPASS_SOURCES`). Keep source labels consistent with those sets when
adding or renaming a fetcher. Sources fall back gracefully (e.g. `reddit_fetcher` reads Arctic
Shift when no API creds are set).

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

**Git Bash heredocs eat backslashes.** A regex written to a file through `python - <<'EOF'`
lost its `\b` (became a literal backspace) and silently matched nothing. Edit code with the
Edit tool or a script file, never a heredoc.

## Feedback: one tap from the phone

Pushes carry verdict buttons (`v:<word>:<url_hash prefix>`); replies map back through
`lead_messages`, land in `eval_cases.json` (gitignored), and `feedback` runs in the HOME loop
only. Details: `docs/scoring.md`.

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
