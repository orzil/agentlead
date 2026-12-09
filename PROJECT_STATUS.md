# AgentLead — Project Status & Session Log

*Last updated: 2026-12-08*

A zero-cost lead-generation agent that monitors freelance/contract opportunities
across the web, filters them to Or's niches (computer vision, OCR, image
processing, ML, algorithms, data visualization, AI automation, AI web/apps),
and will score + push + auto-reply once API keys are added.

---

## What was built (2026-07-04 → 2026-07-12)

### Sources (17 families, all free)
| Channel | Status |
|---|---|
| **Facebook public groups** — logged-out Playwright scraper | 🟢 **19 groups** (16 IL, 3 US); full "See more" expansion, stale-post filter, throttle auto-backoff, 3 runs/day cap |
| Facebook private groups | 13 identified → covered only if user joins + enables email notifications |
| **Freelancer.com** public API | 🟢 running — **⚠️ ON TRIAL: user verdict = too many bids, low rates. Re-evaluate ~2026-07-15; drop or demote if no wins** |
| Braintrust API | 🟢 100%-freelance marketplace, hourly USD rates — best rate quality |
| aijobs.net (HTML + CSRF POST filters: Computer-Vision + Middle-East views) | 🟢 |
| Telegram public channels (t.me/s/) | 🟢 11 channels (IL + global) |
| Reddit (**13** subs via RSS, no key needed) + **sitewide `search.rss`** (`title:(hiring OR task)` queries) | 🟢 |
| **LinkedIn** — job-alert emails (robust, needs 5-min user setup) + logged-out `jobs-guest` scraper (best-effort; guest filters unreliable) | 🟡 email path awaiting user setup |
| **WhatsApp** — discovery only (`discover_whatsapp_groups.py`); user joins by hand, never automated | 🟢 23 live groups found; 2–3 worth joining |
| HN "Who is hiring?" + revived "Freelancer? Seeking freelancer?" | 🟢 |
| Secret Tel Aviv (X-Place removed 2026-11-05: paid registration) | 🟢 |
| RemoteOK, Remotive, We Work Remotely, Arbeitnow, Working Nomads, Himalayas, Jobspresso | 🟢 |
| Company career boards (Greenhouse/Comeet/Workable/Ashby — Israeli CV cos + AI cos) | 🟢 14 boards |
| Upwork/Wellfound | via saved-search email alerts (needs Gmail setup) |

### Filtering (precision gates, added after noise complaints)
Regex classifier runs before any LLM: kills **full-time** posts (incl. 35+ hrs/wk
— user rule), **job-seekers**, **unpaid community/volunteer/data-collection asks**,
**courses/admin noise**, **design/typing spam**; routes **equity/co-founder asks**
to a low-priority `partnership` bucket. Backlog cleaned 1,306 → ~670 candidates.
Gemini scorer rubric updated to match (FT=1-3, unpaid=1-2, equity-only cap 4).

### Outreach machinery (built, awaiting credentials)
- **Auto-reply**: Reddit DM/comment + Freelancer bids; LLM decides per
  `REPLY_DIRECTION`; approve-mode default, daily cap, one reply per lead.
- **Pitch drafts** in every Telegram push (score ≥8).
- **`leads.html`** dashboard: filters + contacted-checkbox + notes (localStorage).
- CLI: `--once`, `--score-backlog`, `--regate`, `--export-html/csv`, `--replies`,
  `--approve-reply`, `--reply-test`, `--stats`.

### Outreach done so far
- 20 CV-focused leads tabled → user messaged the relevant ones → marked `handled`.
- Decision tables delivered: Israeli leads, low-bid leads, fresh projects,
  high-pay part-time. Reddit DM draft ready for the UK AI-automation agency.

---

## User preferences (encoded in the system)
1. **Paid freelance / contract / part-time / hourly only.** No full-time (35+ hrs/wk counts as full-time). No unpaid/volunteer/community asks. Partnerships = separate bucket, browsable on demand.
0. **Based in Israel — remote or on-site-in-Israel only.** Roles locked to another country/region with no remote-from-Israel option (US-only, requires US work authorization/citizenship, LATAM-only, UK-only, on-site abroad) are NOT accessible → gated out (`gate_location`) and the LLM scorer down-ranks them to 1-3 with red_flag "location restricted". Israel / EMEA / worldwide / remote-anywhere are fine. (Added 2026-07-14 after the US-only Braintrust $175/hr false lead.)
2. **Low competition matters** — 20+ bids ≈ waste of time. Facebook/Telegram/Reddit DMs > marketplace bid wars.
3. **Freelancer.com skepticism** — bid floods + low budgets. Trial until ~July 15.
4. Zero cost forever. Never automate the user's Facebook account (logged-out scraping only).

## To activate full autopilot (~20 min of user's time, all free)
1. **Gemini key** (aistudio.google.com) → `GEMINI_API_KEY` → run `python -X utf8 main.py --score-backlog`
2. **Telegram bot** (@BotFather) → instant pushes with pitch drafts
3. **Gmail app password** → email pipeline (Upwork/Wellfound + private FB groups)
4. **Join 6 private FB groups** (AI Automation Experts, SaaS Founders, AI/ML JOBS, London Startups…) + enable "All posts" notifications
5. *(optional)* Reddit username/password → auto-DM; Freelancer OAuth token → auto-bids

## Session 2026-07-14 — Facebook IL/US/UK scan
- **Probed the 4 UK groups** → 3 PUBLIC (flipped to `public: True` in config):
  `UK.Software.Developers`, `ukstartupsgroup`, `devitjobsgroup`; `freelanceuk` = private.
  Public scraper pool is now **22 groups (16 IL, 3 US, 3 UK)**.
- **Scanned 17/22** across 3 runs (FB IP-throttle wall stopped each run early;
  ~7 min cooldown between runs cleared it). Unreached (next session): IL
  `279218118861800`, `webJobsIsrael`, `DevJobsJLM`, `aisrael`, `676381365752971`.
- **No Gemini key configured**, so candidates stored unscored; scored by hand this pass.
- **Yield — genuine freelance fits (IL app/dev groups; US+UK were all noise):**
  - lead 3324 — diary-app MVP (RN/Flutter + Firebase + AI text-summary API, 3–4 wk), fresh
  - lead 3329 — startup wants freelance dev, remote hourly, direct-to-dev (low-comp), fresh
  - lead 3259 — automation freelancer @100₪/hr — genuine but stale (Mar 6), low rate
  - borderline: 3323 (beauty-app co-founder = equity/partnership), 3313 (mktg+automation, weak)
- US/US-facing + UK groups yielded **0 fits**: dominated by service ads, course/affiliate
  promos, educational engagement-bait, funding requests, and spam. Low-signal for Or's niche.

## Session 2026-07-14 (cont.) — Telegram check
- **`t.me` is DNS-blocked on this network** (getaddrinfo fails; telegram.org resolves).
  Patched `telegram_fetcher.py` to detect this and resolve `t.me` via DNS-over-HTTPS
  (Google/Cloudflare) + a `getaddrinfo` shim — the daily loop's Telegram channels now work.
- **`t.me/freelancersIL` is a GROUP, not a channel** → no logged-out `t.me/s/` preview,
  so the scraper can't read it (same limitation as private FB groups). Would need to
  join + Telegram API, or forward its posts to the email pipeline.
- Probed ~40 candidate IL/US/UK handles; only `python_israel` (coding tips),
  `digital_freelancers` (RU freelancers self-advertising), `remotejobs`, `remoteok`,
  `ukjobs` served previews — none are good freelance-client sources.
- Ran the 11 configured channels (234 posts) → **0 genuine freelance leads**: all
  job-seekers, full-time/relocation roles (mostly RU market), or course/webinar ads.
  Telegram is structurally weak for Or's freelance niche, like FB groups.

## Session 2026-07-14 (cont.) — creative source expansion
Scanned new free sources for freelance/contract/part-time only. Findings:
- **A.Team** (vetted invite-only senior-AI network) — live listing "Senior Independent
  AI Engineer / Architect", **contract, remote, explicitly Americas/Europe/ISRAEL**.
  Real production work (clients: Lyft, Google X, D-ID, Sightful). → **Or should apply to
  join the network**, not just this listing. Surfaced via Remotive domain search (already covered).
- **Jobicy** — NEW fetcher added (`fetchers/jobicy_fetcher.py`, wired into main.py JOBS,
  added to DOMAIN_REQUIRED_SOURCES). 142 jobs → gate kills 136 FT, surfaces part-time AI roles.
- **Mindrift / TripleTen** — project-based AI gig platforms (part-time SME / eval work); sign-up destinations, lower fit.
- **Talent networks to JOIN (proactive, push work to Or)**: A.Team, Braintrust, Toptal,
  Gun.io, Contra, Mindrift, Wellfound. Higher ROI than more scraping.
- **Tried & weak**: GitHub bounty search = spam-polluted (bot digests, fake-token bounties);
  genuine OCR/CV issues exist but are mostly *unpaid* OSS (portfolio value only). The Muse = all FT.
  Algora public API endpoint not found (real cash OSS bounties — worth a proper integration later).

## Best freelance leads so far (from the API/RSS broad scan, not FB/Telegram)
- HN Namecoach/Euphonia — Founding Voice AI Engineer, part-time/contract, remote, $30-120/hr
- Braintrust job 17549 — Applied AI Consultant, freelance $175/hr, 20h/wk (⚠️ "US only")
- Freelancer "Runway FOD AI Detection" — real CV project (⚠️ $250-750, 62 bids)

## Session 2026-07-16 — LinkedIn + Reddit expansion + WhatsApp discovery
Three new capabilities, all free-tier, no new dependencies.

**LinkedIn (new, 2 paths, source root `linkedin`)**
- `fetchers/linkedin_fetcher.py` — logged-out `jobs-guest` search + detail endpoints.
  9 queries/run (6 worldwide-remote + 3 Israel), ≤15 detail fetches/run, 3h cadence.
- **Key finding: LinkedIn's guest filters are unreliable AND non-deterministic.** `f_JT`/`f_WT`
  work sometimes (`f_JT=C` vs `f_JT=F` return disjoint sets) but the same query re-run minutes
  later silently ignores them — one probe of `f_JT=P,C,T&f_WT=2&f_TPR=r604800` returned *exactly*
  the 10 jobs an explicit full-time query returned. So the "Employment type" criteria line is
  folded into `raw_text` and `FT_RE` does the real filtering. First live run: 18 cards → 4
  detail-fetched → **all 4 correctly gated `gate_full_time`**. Expect low yield, correct output.
- URLs canonicalised to `linkedin.com/jobs/view/<id>` — cards use country subdomains + slugs
  (`at.linkedin.com/jobs/view/<slug>-<id>`), emails use `/comm/` links; canonical form is the
  shared dedup key across both paths.
- **LinkedIn job-alert emails** = the robust half (LinkedIn can bot-wall the scraper but not its
  own email). Needs ~5 min of user setup — see README §5. `EMAIL_SOURCES["linkedin.com"]`.
- Fixed a latent bug in `email_fetcher._parse_job_alert` that would have bitten LinkedIn: the URL
  was marked seen *before* the anchor-length check, so a job's logo anchor swallowed its title
  anchor and dropped the job. Also benefits Upwork/Wellfound.

**Reddit expansion**
- SUBREDDITS 6 → 13: +PythonJobs (loose gate); +hiring, AI_Agents, n8n, automation, deeplearning,
  LocalLLaMA (INTENT_REQUIRED — full-string keyed, which is how per-sub gating works, since
  `DOMAIN_REQUIRED_SOURCES` is root-keyed and can't distinguish `r/x` from `r/y`). All 7 verified
  live. Interval 15 → 20 min (13 subs × 8s ≈ 2 min/run).
- **New: sitewide `search.rss`** (`fetch_search()`, source `r/search`, hourly, `t=week`).
  Plain keyword queries were a noise generator — **measured 14/20 passed the gate, 0 real leads**
  (career-advice threads, seeker self-promos, SEO listicles). Anchoring queries on
  `title:(hiring OR task)` surfaced real gigs instead (`[Hiring] AI camera app $8k–$15k`,
  `Cocos2d-x $50–120/hr contract`). `search.rss` also mixes *subreddit* hits with post hits →
  `_parse_feed` keeps only `/comments/` permalinks. `t=week` + URL dedup ⇒ each post scored once,
  so hourly polling is nearly free.
- **Strengthened `SEEKER_RE`** (helps every source): caught seekers were slipping past by
  inserting adjectives — "Looking for **Full-time & Freelance** Opportunities", "Open to
  **Freelance & Part-Time** Opportunities", "[Hiring Me]", "I need clients", "available for
  freelance work". Regression-tested: 5/5 seekers gated, 4/4 real leads still pass.

**WhatsApp discovery (`discover_whatsapp_groups.py`, new)**
- Discovery only, **never automated** — no logged-out read surface exists and WhatsApp Web
  automation risks the user's personal number. Output is a ranked joinable list; user joins by hand.
- Surfaces: `mine_db` (invite links inside already-fetched posts — zero network), `search_reddit`
  (keyless `search.rss`, the reliable one), `search_ddg` (captcha-detects and skips).
- Validation verified live: live invite → `og:title` = group name; revoked → HTTP 200 with
  **empty** `og:title`.
- **First run yield: 40 invite codes** → 23 live, 2 revoked, 15 queued behind the per-run cap
  (35 Reddit search, 4 mined from stored Telegram/FB posts, 1 DDG — DDG was only partly walled
  from this IP).
- **Surface quality (measured, differs from expectation):** *mining the DB was the best surface* —
  it produced the single genuinely useful hit, **`GCV - משרות פיתוח לבעלי ניסיון`** (Israeli
  dev-jobs group), with zero network calls. *Reddit search was high-volume but low-signal*:
  dominated by Indian student-cohort/internship groups ("IIT Guwahati M.Tech Data Science 2026",
  "Ediglobe Internship") that match the domain words but never carry client work — three of them
  initially scored high enough to trigger a Telegram ping. Added `WA_NOISE_RE` (cohort/course/
  internship patterns → relevance 0): now only 3 groups qualify to notify (2 IL jobs groups +
  "AI Jobs 26'"). **Implication: the daily mine-the-DB job is the valuable half; `--search` is a
  monthly-at-most manual chore.**
- New `whatsapp_groups` table + daily `whatsapp` job (mine + validate 10 + rescore + ping).
  Network *search* stays manual (`--search`). `rescore()` re-applies the keyword scoring on every
  run (free, no network), so tuning the regexes retroactively fixes the whole table.
- Fixed before it shipped: `notify_new` originally used a global "last notified" timestamp, which
  would have silently *never* notified any group validated on a later run than the one that found
  it (i.e. most of them, given the cap). Now a per-row `notified` flag + a small idempotent
  `_migrate()` in `db.connect()` (the first migration this project has needed).

**First full `--once` run with all 3 new capabilities (2026-07-16 16:48–17:09)**
- 166 new gate-passed candidates. **58 (35%) came from the new sources**: r/search 22, linkedin 12,
  r/AI_Agents 8, r/deeplearning 6, r/PythonJobs 5, r/n8n 4, r/automation 1. Expanded Reddit alone
  produced 37 candidates from 254 posts.
- Dedup confirmed working across runs: reddit_search 58/66 duplicates, linkedin 6 dupes via the
  canonical URL (scraper ↔ earlier run).
- **Reddit rate-limits hard when hammered** — the 13-sub pass took 12 min today (vs ~2 min
  expected) because testing had burned the budget. The 20-min interval still covers it, and the
  20s/40s backoff absorbed every 429 without losing a sub. Watch it; free PRAW creds are the
  escape hatch if it persists.
- **Fixed a real location-gate gap found in the results**: `LOCATION_BLOCK_RE` required "must be
  **a** US citizen", so US staffing ads phrased as an eligibility list — "( Must be US Citizen or
  Green Card )", "USC/GC only" — sailed through (lead 4065, an on-site St Louis role). Added the
  green-card/USC-GC forms; regression-tested that remote-worldwide/EMEA/Israel posts still pass.
  `--regate` over the backlog reclassified 1 existing lead to `gate_location`.
- **Observation, not fixed:** `hn/freelancer` is **19/20 "SEEKING WORK"** — i.e. competitors
  advertising themselves, not clients hiring. `SEEKER_RE` catches them via the thread's own
  marker; one post (4230) omitted the marker and slipped through. If that source keeps yielding
  ~0 clients, consider requiring "SEEKING FREELANCER" for `hn/freelancer` — that would gate the
  whole source today, which is arguably correct.

**Known weakness (pre-existing, now more visible):** `STRONG_DOMAIN_RE` includes bare `algorithm`,
so "the YouTube algorithm" rescues video-editing spam from `SPAM_RE`. Cross-posted spam collapses
via fuzzy dedup and the scorer rates it 1–2, so it costs ~1 Gemini call. Left alone — narrowing
`algorithm` risks losing real algorithm gigs (a core niche).

## Session 2026-08-06 — went live: keys, cloud deploy, FB discovery, Easy Apply

**The agent had been dead for 11 days** (last run 2026-07-26) and was both blind and mute:
no Gemini key, no Telegram chat id. Both now configured and verified end-to-end.

**Live now**
- **Telegram**: chat id configured in `.env` (gitignored), `--test-telegram` delivered.
- **Gemini**: key works, 50 models, `gemini-flash-latest` selected; sample Hebrew-OCR gig scored 10/10.
- **Cloud**: repo `orzil/agentlead` (private), 3 secrets set, both workflows registered and running.
  `.gitignore` widened to `*.csv` + `rc.txt` — those held scraped posts with real posters' names.

**Freelancer.com dropped** (decision was 3 weeks overdue). Fetcher deleted, auto-bid path removed
from `replier.py`, config cleaned, `SUPPORTED` now Reddit-only. **482 unscored Freelancer leads
retired** — they were 35% of the backlog and would have eaten a third of the daily Gemini quota on
a dead source. Backlog 1,380 → 898.

**New: `discover_fb_groups.py`** (mirrors `discover_whatsapp_groups.py`; new `facebook_groups`
table). Public groups graduate into `FACEBOOK_GROUPS`; private ones become a ranked join list
(`facebook_groups.md`, **14 private groups**) + a Telegram ping. The agent never sends a join
request. New weekly workflow `.github/workflows/fbgroups.yml` runs discovery **and** probing in the
cloud — decided after measuring that both surfaces wall the home IP.

**LinkedIn Easy Apply pass** — `f_AL=true`, source label `linkedin/easyapply`, `⚡ Easy Apply` in
the push, sorted after Israel in the detail-fetch priority. 9 → 17 queries/run.

**Two blockers hit and fixed late in the session**
- **GitHub refused runners for the private repo** — `"The job was not acquired by Runner of type
  hosted even after multiple attempts"` after 15 min. Not a queue delay: private-repo Actions need
  free minutes available on the account. **Repo flipped to public** (user's call) and a run picked
  up a runner within seconds. Before flipping, git history was scanned for secrets — the Telegram
  chat id had leaked into this file, so it was purged with `filter-branch` and force-pushed. `.env`,
  `leads.db`, `*.csv`, `*.log`, `rc.txt` were all confirmed absent from history.
- **Gemini free tier is far smaller than assumed.** The key died after **~20 scoring calls** with
  `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, and then *every* model 429'd — including ones
  never called — so the daily cap behaves project-wide. `scorer.py` had claimed ~1,500/day.
  Two fixes: (1) a per-day 429 now short-circuits instead of retrying 3× with 20s/40s backoff
  (~70s wasted per lead, measured 12 cycles); (2) **hybrid scoring** — Gemini first for judgement,
  then automatic fallback to **local Ollama** (`qwen2.5:7b` on the RTX 4060), which has no quota.
  The fallback self-disables after one connection error so it no-ops on the Actions runner.
  Verified: a Hebrew CV post scored 8/10 in 8.8s locally, budget + work_type parsed correctly.
  Also dropped `gemini-2.5-flash` (now closed to new users) from the preference list.

## Session 2026-08-10/11 — speed, feedback, and the first accuracy number

**Speed.** `PUSH_THRESHOLD` 8 → **6**: at 8 a score-7 never reached the phone, and
the $100–150/hr Tel Aviv CV contract sat waiting for a digest. Polls tightened
(email 5 min, reddit 10, fbsearch 45, cloud_sync 20). The cloud now **scores and
pushes directly** — `OPENROUTER_API_KEY` reached its secrets, removing the ~2h
wait for `cloud_sync`.

**Feedback loop.** One-word Telegram replies (`good`/`fulltime`/`old`/`lowpay`/…,
plus `less`/`more` to retune volume) are recorded against the lead and appended
to `eval_cases.json`. `notifier._send_raw` returns a message_id now; the
`lead_messages` table maps replies back. Every accuracy fix until now came from
Or catching something and explaining it in chat, then being forgotten.

**`test_gate.py` — 15/15.** Every lead he rejected, plus the YOLO POC he liked,
which must still pass.

**Gate audit — the headline result.** 2,271 recent rejections re-scored blind:
`full_time` **0.0%** false negatives over 1,190 leads, `offtopic` **2.0%**,
everything else 0–4%. The gate is accurate; **`offtopic` is the only real
over-killer**, which matches it having missed YOLO/OpenCV until 2026-08-09.
**14 leads resurrected**, visible ≥6 went 15 → 29. Best recovery: an 8/10
EU/Ireland GenAI role killed as offtopic.

**Also fixed:** LinkedIn-alert enrichment crashed the whole email job with a
missing `timezone` import (the channel was dead for a day); X-Place moved its
endpoint under `/il/`; secrettlv's WAF 403s now skip the run instead of paging;
pitches rewritten (short, question-ending, Hebrew-or-English only, never an
invented credential) after the model emitted its own checklist to Or.

**Open for next session:** Reddit reply credentials (built, guarded, idle);
WhatsApp second number (built, dormant); `offtopic` keyword widening per the
audit; 🔔 All posts on the newly joined Facebook groups.

## Session 2026-08-13 — the cloud pass was being killed mid-run

**The finding: 2 of the last 3 scheduled cloud runs were cancelled at exactly
30:00** — `timeout-minutes: 30`, not a queue problem. `run_once` walks `JOBS`
in order, and on a GitHub IP the front of that list is far more expensive than
it is locally:

| job | cloud cost | why |
|---|---|---|
| `email` | ~2 min | |
| `reddit` | **13–17 min** | Reddit 429s nearly every sub from a datacenter IP, so the 20s/40s backoff fires ~11 of 13 times |
| `reddit_search` | 2–5 min | same |
| `linkedin` | 5–7 min | |
| everything else (~15 jobs) | **~7 min total** | cheap |

So the pass finished only when Reddit behaved. When it didn't, **every source
after `linkedin` was lost** — aijobs, companies, telegram, weworkremotely,
jobboards, jobicy, remotive, fbsearch, whatsapp, feedback, linkcheck. Not a
slow degradation; a clean cut at 30:00. The tail is the cheap part — the
variance is all upstream, which is why raising the ceiling fixes it rather
than trimming sources.

- **`timeout-minutes` 30 → 50.**
- **Night cadence**: full passes added at 23:17 / 01:17 / 03:17 UTC on top of
  the existing 21:17 → 00:17–06:17 Israel. US/CA clients post through their
  working day, which is Or's night; he's asleep for all of it, so this is the
  cheapest throughput on the board. Each pass blocks at most ~2 `fbnight`
  slots (shared concurrency group), which is a good trade: `fbnight` finds
  *groups*, the full pass finds *leads*.
- **`fbnight` extended to 04:45 UTC** (06:00–07:59 Israel). It is the only
  workflow that uploads `leads.db` as an artifact, so without a morning slot
  everything the 03:17 and 05:17 passes find sits in the Actions cache until
  the *next* night — `sync_cloud` would pull a snapshot from 02:45 UTC.
- **`morning.yml`** at 04:25 UTC (07:25 IL) → `--morning-report --notify`.

**`--morning-report [PATH] --hours N` (new)** — markdown table of everything
found in the window, score-ordered, unscored last (the cloud's LLM budget can
die mid-night and a gate-passed unscored lead is still worth an eyeball).
Also `--only`/`--skip` for `--once`, so a pass can be split across two
workflows if the timeout ever bites again.

**Delivery is Telegram only, and the report is gitignored.** The repo is
public and the table is lead data — summaries, budgets, permalinks to real
people's posts — the same reason `leads.html` and `*.csv` are already
excluded. `morning.yml` prints the report's line count and never its content,
because workflow logs on a public repo are public too.

**⚠️ Pre-existing exposure, flagged not fixed:** `fbnight.yml` uploads the
whole `leads.db` as a build artifact on a **public** repo, 3-day retention.
`sync_cloud._newest_artifact` is built on that artifact, so removing it breaks
the only path that brings cloud leads home — Or's call, not a silent change.

### The real ceiling is scoring, not finding (measured 2026-08-13)

Fixing the timeout exposed the next constraint. In the cloud, **all three
scoring backends were dead at once**: Ollama (no runner GPU, by design),
Gemini (daily free tier, ~20 calls), and OpenRouter. The OpenRouter headers
are unambiguous:

```
"Rate limit exceeded: free-models-per-day"
x-ratelimit-limit: 50   x-ratelimit-remaining: 0
x-ratelimit-reset: 1786665600000  -> 2026-08-14 00:00 UTC (03:00 IL)
```

**50 requests/day**, resetting at 00:00 UTC. Gemini's resets ~07:00 UTC. So the
21:17 and 23:17 UTC passes cannot score at all, and only the 01:17 / 03:17 ones
have budget. An unscored lead is **never pushed to Telegram**, so this — not
source coverage — is what caps how many leads actually reach Or's phone.

- **`_openai_chat` has no `_throttle()` call** (only the Gemini path does), so
  the provider chain fired 10 calls in 5s and 429'd on all of them. Looked like
  the bug; **it is not** — a probe with 8s of spacing still 429'd, and the
  header says the daily bucket is empty. Throttling would not have helped.
  Left alone deliberately: measured, not guessed.
- **New workflow step `--score-backlog 25`** after each pass. Nothing ever
  re-visited a lead once stored unscored, so a lead found while the quota was
  dead stayed unscored forever. Now the post-reset passes spend their fresh 50
  on the night's earlier finds. Capped at 25 so one pass can't eat the bucket.
- **`GROQ_API_KEY` / `CEREBRAS_API_KEY` are already wired** into `config.
  LLM_PROVIDERS` and into both workflow steps; `active_providers()` filters out
  empty keys, so they are inert until the secrets exist. **This is the highest-
  value 3-minute user action after the Gmail password** — Groq's free tier is
  ~14k requests/day against OpenRouter's 50, which would end cloud unscoring
  outright.

**Also seen, not acted on:** `r/freelance_forhire` 404s after its backoff
(dead or renamed — unverifiable from Or's IP, Reddit 403s it entirely); two
leads/run die on `scoring failed: Unterminated string` (truncated LLM JSON,
`status='error'`, 6 so far).

## Session 2026-08-08 (night) — worldwide client-side group discovery

**Why US/UK produced nothing** — answered, and it was our fault, not the market's. The 16 Israeli
groups are **"דרושים" groups where clients post work**; the 6 US/UK ones were **developer
communities**. All 10 good FB leads came from the former, 0 from 44 posts in the latter. The
variable was never the country — it is who posts.

- **Query set rewritten around buyers**: founders, SaaS/agency/business owners, "looking for a
  developer", "need an app built", across US/UK/CA/AU/NZ/IE/ZA/SG/UAE. 34 queries. Dev-community
  names moved to `FB_NOISE_RE`; client-side words score relevance. Hebrew set untouched.
- **The gap that made discovery pointless**: `facebook_public_fetcher` read only
  `config.FACEBOOK_GROUPS`, so a discovered group was never scraped. Pool is now config ∪ promoted.
- **`fbnight.yml`** — every 30 min, 20:00–05:00 Israel, ~19 runs. Many small runs on fresh IPs is
  the whole point; one long run gets walled in minutes. 2 DDG queries + 2 probes + 4 smoke-scrapes
  per run. Commits `discovered_groups.json` back to the repo, because the cloud's `leads.db` lives
  in the Actions cache and is a different database from the local one.
- **Promotion redesigned after the first live run.** Requiring a successful probe was a no-op —
  Facebook throttled the runner after 2 probes, so nothing reached `status='public'`. Promotion now
  rests on the name (relevance ≥2 from DDG titles, zero Facebook cost) and the smoke-scrape does
  the verifying: proves public, counts gate-passing posts, demotes after 2 zero-yield visits.
  It uses the **free regex gate, not the LLM** — cloud runners have no Ollama and the Gemini free
  tier dies after ~20 calls/day.
- **Measured after two verification runs:** 96 groups discovered, **15 promoted into the rotation**
  (`automationisrael`, `n8nil`, `ai.israel.official`, `israelaiorg`, `israel.hightech`, …).
- **Known limiter, not a bug:** Facebook throttles the runner within ~2 page loads, so probes and
  smoke-scrapes abort early most runs. The 3-consecutive-`gone` guard reports it rather than
  writing garbage. Realistic yield is tens of verified groups per night, not hundreds.

## Session 2026-08-08 — email path live, two real bugs found

- **Gmail IMAP connected** (app password added; the first attempt was the real Google password, the
  second had the 16 chars but kept its spaces). Inbox holds **236 LinkedIn job-alert emails**, 189
  facebookmail. First ingest of 30 days: 98 leads → **3 instant Telegram pushes**.
- **Backlog fully cleared**: 0 unscored, 1,123 scored, via the Ollama fallback. 60 leads ≥7, 7 ≥8.
- **BUG (fixed): alert-email subject leaked into every job.** LinkedIn names each alert after one
  promoted job (*"Computer Vision & ML Expert at Alignerr: up to $150/hour"*), and the subject is
  prepended to every job parsed from that email — deliberately, for the domain gate. Unfenced, the
  scorer billed **Mobileye and Wayve full-time roles as "$150/hour contract"**, putting three false
  8s at the top of the list. The subject is now fenced with an explicit "ignore any pay rate in
  this" marker. Re-scoring the 42 stored alert leads: 36 low, 4 digest, **2 genuine** pushes.
- **BUG (fixed): the FB prober wrote garbage when throttled.** A throttled IP and a dead slug share
  one signature (bare "Facebook" title, no articles). Run with `probe_cap=40`, a GitHub runner
  returned **40/40 "gone"** — including groups already verified real. Now 3 consecutive "gone"
  aborts the run, `gone` is re-probeable rather than final, and the default cap is 10.
- **Reddit search added as an FB-discovery surface** — DDG challenged the GitHub runner too
  (HTTP 202), so it was the only network surface left. From the cloud it found **47 new groups**
  (13 locally), which is now the main way the group list grows.

### Measured this session (all changed a decision)
- **`f_AL=true` IS honoured; `f_JT` is NOT.** Easy Apply returned only 3/10 overlap with the
  unfiltered baseline (real filtering), while `f_JT=C` returned 10/10 identical ids and 4/4 detail
  pages said "Employment type: Full-time". Confirms and sharpens the July finding.
- **Easy Apply cannot be detected per-job logged-out.** Every guest detail page carries the same
  `apply-link-offsite…contextual-sign-in-modal` markers — sign-in chrome, not a job signal. No
  `applyUrl`, no "Easy Apply" string. Hence the flag comes from *which query found the job*.
- **DuckDuckGo is the only search engine still serving organic results** (8 FB slugs, 4 new).
  Bing, Startpage, Mojeek captcha-walled; Brave 429'd. DDG then challenged this IP (HTTP 202)
  mid-session, POST and `/lite/` included → moved to cloud.
- **`mine_db` is useless for Facebook**: all 17 slugs in 6,794 stored posts were already in config,
  0 new. Opposite of WhatsApp, where DB-mining was the best surface — FB posts link their own group.
- **LinkedIn job alerts are ALREADY arriving in Gmail daily** (this doc previously said "awaiting
  user setup" — wrong). `jobalerts-noreply@linkedin.com` is delivering on-target leads right now:
  *"Computer Vision & ML Expert at Alignerr: up to $150/hour"* (recurring), *"Senior Computer Vision
  Engineer at ShipIn Systems"*, *"Data Engineer (5-month part-time contract) at Dragons Group"*.
  **The only missing piece is the Gmail app password.** This is now the highest-value user action.
- **Or's `facebookmail.com` mail carries no professional groups** — his joined groups are
  apartment/neighborhood groups (נווה אביבים, דירות בתל אביב), and no group has "All posts" on. So
  the FB email channel currently yields exactly zero. Only real find: the Hebrew group
  *"בינה מלאכותית בגובה העיניים | AI פרקטי"* (slug not yet resolved).

## Session 2026-09-06 — the email job was dying on a Hebrew charset

- **BUG (fixed): `unknown encoding: iso-8859-8-i` killed every email pass.**
  `_decode_header` decoded each MIME header with the charset the *sender* declared:
  `text.decode(enc, errors="replace")`. `iso-8859-8-i` is a mail charset, not a Python codec
  name — the `-i`/`-e` suffix is RFC 1556 bidi *directionality*, the same Hebrew bytes as
  `iso-8859-8`. `codecs.lookup()` therefore raises **`LookupError` before any byte is decoded**,
  which `errors="replace"` cannot catch. Nothing wrapped it, so it escaped `fetch()` and became
  the Telegram error alert.
- **It cost far more than the two alerts suggested.** The `From` header is decoded at
  `email_fetcher.py:261`, one line *before* `_source_for()` decides whether the mail is even a
  lead source — so a Hebrew college-helpdesk mail took the whole job down. And the loop runs
  newest-first (`reversed(ids[-300:])`), so every alert **older** than the offending mail was
  skipped and never marked seen, in every 5-minute run, until it aged out of
  `IMAP_LOOKBACK_DAYS`. The error alert is throttled to one per job per 6h, so "2 messages"
  meant ~12h of continuous failure.
- **Measured on the live inbox** (67 messages, 3-day window): header charsets were
  `utf-8` ×46, `windows-1255` ×2, **`iso-8859-8-i` ×8** — all 8 from one Hebrew
  university-helpdesk sender, i.e. a sender with nothing to do with leads.
- **Fix:** one `_decode_bytes(data, charset)` helper, used by both `_decode_header` and
  `_get_html_and_text`. It normalises known mail-charset aliases (`iso-8859-8-i/-e` →
  `iso-8859-8`, `unknown-8bit`/`x-unknown`/`default` → utf-8, `ks_c_5601-1987` → cp949) and on
  `LookupError` falls through utf-8 → cp1255 → **latin-1**, which maps every byte and so can
  never raise. Signatures and call sites unchanged.
- **Same root cause was also failing silently in the body path.** `_get_html_and_text` wrapped
  its decode in `except Exception: continue`, so a Hebrew-charset *body* was not a crash — it
  was an empty string, i.e. a lead quietly stripped of its text. Those bodies decode now. Worth
  remembering given that Hebrew "דרושים" groups produced all 10 good leads.
- **Verified end to end:** `--once --only email` → exit 0, **23 leads extracted, 23 enriched,
  1 Telegram push**, gate split `{full_time: 13, seeker: 2, stale: 2, duplicate: 4, low: 1}` —
  the full-time-heavy split is the expected LinkedIn shape. `test_gate.py` still 15/15.

## Session 2026-10-06 — pivot from "watch postings" to "reach out"

**Why:** ~9.5k posts stored, ~5 pushed, 20 handled; Or reported no replies and too low-paying or
full-time leads. Public postings are the most competitive channel. Plan is in
`~/.claude/plans/i-tired-to-get-cosmic-meadow.md` (A WhatsApp, B outbound, C conversion, D domains).

**Done**
- `config.py`: `_DOMAIN_EN`/`_DOMAIN_HE` widened (machine vision, inspection, medical imaging, LiDAR/SLAM,
  VLM, document AI/IDP, RPA/AI automation, dashboards, data annotation + Hebrew equivalents).
  `test_gate.py` 15/15. Re-run `audit_gate.py` once new traffic accumulates.
- **`outbound.py` (new, drafts only):** `pipeline.ingest` now calls `outbound.capture()` when the gate
  rejects a fresh full-time post that has a strong domain term and a feasible location -> `prospects`
  table (new in `db.SCHEMA`). `job_outbound` sends ONE Telegram batch/day (5 prospects) with a
  contract-capacity pitch. `--outbound-dry-run` previews. Or contacts them by hand.
  Stored full-time rows were all >14d old (backfill = 0), so the table fills from new traffic.
- **Security fix:** `scorer.generate` and model discovery logged httpx errors that embed
  `?key=<GEMINI_API_KEY>`; now redacted. `agent.log` already holds 6 earlier copies — **rotate the
  Gemini key if that file ever leaves this machine.**

**Still to do:** WhatsApp (waiting on Or's extra phone number; reader is read-only, local, allowlisted, polled
every 15 min); `feedback.py` verdicts for prospects (sent/replied/won) + day-3/7 follow-up reminders;
proof-assets page; funnel report; add `GROQ_API_KEY` GitHub secret; talent-network applications (A.Team,
Braintrust, Toptal, Gun.io, Contra, Alignerr/Mindrift).

## 2026-10-09 — WhatsApp night hunt (`wa_night.py`, `wanight.yml`)
Goal: 50 relevant WhatsApp invite links (HE+EN) by morning for Or to join by hand on the second phone.
- Cloud slices every 20 min 20:00-05:59 IL (UTC+3 until 25 Oct; shift crons an hour after), own `wa.db` cache +
  own concurrency group (`fbnight` every 15 min on `leadagent` would drop pending runs). Final run 05:50 IL
  (`--select --notify`) validates, LLM-rates names in batches, Telegrams the top 50, commits `whatsapp_top50.md`.
- Surfaces: Reddit search.rss, GitHub code search (runner token), public Telegram channels, DDG (+ directory pages it
  surfaces), stored leads.db. Verified: first cloud slice found 40+40+51 invites, validation works from GitHub IPs.
- Logs print counts only. Group list goes to Telegram. The agent never joins anything.
- Next: Or joins the links, gives me the second number, then `whatsapp_reader.py --pair/--groups`, set
  `WHATSAPP_GROUP_ALLOWLIST`, run `--listen`.

## 2026-10-09 night — fixing the hunt, WhatsApp ingestion, outbound v2
- **First hunt under-delivered**: only 4 of ~30 cron slices fired (GitHub throttles frequent crons), list = 15
  groups, 0 Hebrew, all student/regional. Fixes: `wanight.yml` is now **self-chaining** (each slice waits 7 min and
  dispatches the next; crons are an hourly backstop; ends with a select run after 02:45 UTC); `FOREIGN_RE` drops
  other-country/language names before the LLM; rating prompt now says Or is in Israel and wants HE/EN only;
  seeded directory crawl (asmarketing.co.il, wp-index.co.il, whatsgrouplink, Hive Index topic -> community pages);
  `wa_research_links.txt` holds links found by 3 research agents (20 links -> 12 live, 8 dead/wrong).
  `wa_night.py --add-links FILE --via manual|research` ingests extra links (manual = Or's own groups, tier A).
- **WhatsApp ingestion pre-built**: `INTENT_REQUIRED_ROOTS={"whatsapp"}` (domain AND hiring intent), Hebrew
  freelancer-for-hire patterns added to `SEEKER_RE`, stable message ids in `whatsapp_reader._to_lead`
  (`hash()` is salted per process), 4 new `test_gate.py` cases (19/19). Fake messages through reader -> gate ->
  scorer verified. Observation: the local model hallucinated "over a month old" on a same-day post.
- **Outbound v2**: `outbound_news.py` (TechCrunch AI + Geektime IL funding/launch news -> prospects), one Telegram
  message per prospect, `sent/replied/won/skip` verdicts via `feedback.py`, day-3/7 follow-ups, morning-only send
  window (04-09 UTC).
- Drafts (gitignored): `portfolio_draft.md`, `talent_networks.md`, `MORNING_PLAN.md`.

## 2026-10-18 — WhatsApp groups joined + read on the second phone (`wa_phone.py`)
- **Hardware:** second SIM in a Galaxy S9 (Android 9, Hebrew UI, old active account), USB to this PC,
  ADB authorized, screen lock set to None by Or. adb at `%USERPROFILE%\tools\platform-tools`.
- **No linked device.** Or ruled out WhatsApp Web; neonize/Baileys removed from `whatsapp_reader.py`
  (only `_to_lead` remains). `wa_phone.py` drives the official app via `am start` + `uiautomator dump` + taps.
- **Join:** targets = `whatsapp_top50.md` (pulled each pass), Or's order (freelance/AI first, general boards
  last), ≤1 join/pass, 09–21 IL, 6/day, 90-min gap. Get-rich sheets skipped (`SCAM_RE`; "AI Freelancers"
  was one). Admin-approval groups → `requested`, rechecked daily. Day 1: joined *Secret Machine Learning Jobs*.
- **Read:** chat list scrolled to top (WhatsApp keeps scroll position), allowlisted groups with an unread
  badge opened, screens dumped to the bottom. Verified ids: `message_text`, `caption`, `date`,
  `conversation_row_date_divider`, join sheet ids. **Unverified:** group sender ids (`name_in_group*`) -
  only admin-only groups to test on; kv `wa_bubble_ids` collects the real ids seen. Long "read more"
  messages are read truncated.
- **Questions as leads:** prefilter verdict `question` (WhatsApp: strong domain + question marker, not a
  learner ask) → `scorer.score_question` (Ollama first) → ❓ push with angle + `wa.me` link. `test_gate.py`
  24/24 incl. 5 new cases. End-to-end test pushed one ❓ and one 🎯 (both 8/10) to Telegram.
- **Schedule:** Task Scheduler is *access denied* for this account (even unsandboxed), so `wa_loop.py`
  (pythonw, Startup-folder shortcut "AgentLead WhatsApp", localhost-socket single instance) runs
  `main.py --wa-pass` every 2h. PC sleep set to never on AC. Daily "WhatsApp phone OK" Telegram heartbeat.
- **Known gap:** Telegram feedback words on WhatsApp pushes are lost when the cloud's `feedback` job polls
  first (separate offsets; the cloud DB has no WhatsApp leads). Pre-existing for cloud_sync too.

## 2026-10-19/20 — join-all burst, and why the first day read nothing
- **Join-all** (`wa_phone.py --join-all on`, Or's call): 3–8 min random gaps, 08–23 IL, 50/day, ≤60 min
  per pass; `wa_loop` re-runs every 5 min while it's on. Stops itself after 3 failed joins in a row.
  First evening: 14 joined, 21 requested (admin approval), 1 dead, 13 left for the morning.
- **0 leads on day 1 were three bugs, not quiet groups:** (1) the unread badge's count is in
  `content-desc` ("3 הודעות שלא נקראו"), its `text` is empty → `_unread` never fired; (2)
  `recheck_requested` → `_set_group(code)` with no columns built `SET , last_checked` → sqlite error
  *before* `read_pass` on every pass once a request was 24h old; (3) four passes died on
  "uiautomator dump failed" (now: pkill uiautomator + relaunch before the last retry). Stages now run
  independently (`_stage`); errors are raised only after ingest. Sender id confirmed: `name_in_group_tv`.
- **First real messages:** the "Secret … Jobs" groups are a secrethunter.io bot feed of full-time roles
  (gated out, correctly). Their shared template fuzz-matched as duplicates → `db._id_links`: two posts
  whose per-posting links differ are never dups. A `?utm_source=` made one a "question" → URLs are
  stripped before `QUESTION_RE`. `test_gate.py` 25/25.
- **More groups:** invite links pasted inside our groups are queued (`found_via='in_group'`, priority
  3000+) and vetted on the join sheet (`_on_topic`: jobs/dev/AI/client-side words, no cohorts/foreign).
  `whatsapp_tried.txt` (codes only) is pushed daily and `wa_night.select_top` skips those codes, so the
  morning list is new groups instead of the same 50.
- **Not built:** tapping "קרא עוד" — no truncated message existed yet to verify where the span sits (a
  wrong tap opens a link). kv `wa_truncated_seen` counts them; build it when that's > 0.
- **Heartbeat** now adds top 3 groups by pushed leads (7d) and the groups silent 7d+ (report only).
- **Or, 2026-10-20: "part time, contract, freelance - only relevant ones".** The lists were mostly
  full-time boards. `config.WA_FREELANCE_GROUP_RE`/`WA_BUYER_GROUP_RE` now rank first (phone join order
  + `wa_night._rank` +4), `WA_SKIP_GROUP_RE` (secrethunter "Secret X Jobs" feeds, career/job-seeker
  communities, DevOps/QA/cyber/marketing/SEO, senior/junior salary boards) is never joined or listed;
  10 gig/contract DDG queries added. A daytime burst of 8 cloud slices grew the pool only 1815 → 1818:
  **the public discovery surfaces are saturated** — new groups now come mostly from in-group links.
- **CV focus (`wanight.yml` input `focus=cv`, `wa_night.py --focus cv`):** 18 slices of CV-only queries
  (IL/US/EU, OpenCV/YOLO/image processing/machine vision/medical imaging) found ~22 invites, pool
  1818 → 1829 live, and only **one** CV-named group reached the list ("Computer Vision LLM"). Public
  WhatsApp CV groups barely exist; CV groups (`config.WA_CV_GROUP_RE`) now join first when found.
- **Cloud scoring was dead:** OpenRouter's nemotron-super provider 404s ("Function not found"), so with
  Gemini's quota gone cloud leads were stored unscored and never pushed. Primary is now
  `minimax/minimax-m3.1-flash:free` (backup: super). First pass after: backlog scored 25, pushed 1.

## 2026-10-20 evening: hunt where work is asked for, plus an outreach lane
**Why:** after day 1 the phone had read 27 messages from 30 groups, and all 27 were full-time
job-board posts (the secrethunter feeds, the LogOn board), correctly gated. Freelance work is asked
for in client communities, passed on between freelancers and dev shops, or latent in companies that
need it, which takes outreach. Or agreed to spend ~10 min a day sending drafted messages.

- **Never silent again:** `main.py --funnel [DAYS]` (counts only, also a `leadagent.yml` step) and a
  `scoring_watch` job that alerts when more than 30 leads from the last 24h are unscored. Unscored
  leads sit at `status='scored' AND score IS NULL`, not `new`.
- **Phone:**
  - It no longer opens joined groups matching `WA_SKIP_GROUP_RE` (Or: stay, stop reading). The
    secret… Freelance/Remote/Machine-learning feeds are still read.
  - The dump flake (12 failed passes, 17:48–18:06) is fixed by turning the phone's animations off.
  - "Waiting for this message" placeholders are skipped.
- **Gate:**
  - `WA_JOB_CARD_RE` makes a job card or salaried ad in WhatsApp `gate_full_time`, so an in-domain
    one becomes a prospect instead of a ❓.
  - Recommendation asks ("מישהו מכיר מפתח…", "can anyone recommend a … developer") count as ENGAGE.
  - `test_gate.py` 28/28.
- **Hunt:**
  - `wa_night --focus client` adds client/work-passing DDG/Reddit queries and community hubs
    (linktr.ee, meetup, lu.ma pages are crawled by `surf_dirs`). The night chain now keeps its focus.
  - `WA_BUYER_GROUP_RE` gains business-owner, automation and no-code words.
  - t.me handles seen anywhere become candidates. `validate_tg` (in `--select`) promotes live,
    gate-passing channels to `telegram_found.txt`. `telegram_fetcher` adds them to its pool and
    demotes after 3 zero-pass days.
- **Search:** 7 recommendation/subcontract FB search-index intents and 1 Reddit query
  (YOLO/video/extraction).
- **Outreach:**
  - `agencies_il.jsonl` (39 Israeli dev shops/AI consultancies, researched, gitignored) is dripped
    2 a day by `outbound.drip_agencies` with a subcontractor pitch (`AGENCY_PROMPT`).
  - The local phone pass now runs its own outbound batch (WhatsApp prospects + agencies). The cloud
    keeps news.
  - Globes tech and Globes English feeds were added. The CTech/NoCamels/Geektime-EN feeds 404.
  - Full-time prospects must name a core skill (`_CORE_RE`); a recruiting ad got in on "חשבוניות".
  - ❓ pushes carry a ready-to-paste answer (`leads.reply_draft`).
- **Scorecard:** every Sunday from 09:00 IL, per source and per outreach, from both the cloud and
  the phone PC.
- **Marketing kit** (`marketing_kit.md`, gitignored): LinkedIn post (HE/EN), weekly post ideas,
  profile blurbs, the group-answer playbook.

## 2026-10-21 night: leads that arrive by themselves (Or: no outreach for now)
- **Leak fixed:** `fbnight.yml` had been uploading `leads.db` in plain text as an artifact. On a
  public repo, any signed-in GitHub user can download those.
  - The upload is now `leads.db.enc`: AES-256 with `openssl -pbkdf2`, key `DB_EXPORT_KEY` (repo
    secret plus Or's `.env`). There is no plaintext fallback.
  - The 16 plaintext artifacts were deleted.
  - `sync_cloud.py` decrypts the artifact. The cloud→home sync works again, and 61,744 cloud
    leads were merged locally, so local analysis and the Ollama audit now run on real data.
- **60-day winners review** (54 leads ≥6, cloud DB, read locally):
  - The most frequent paid kind is AI-training/expert contracts: micro1, Mindrift, Alignerr,
    Mercor, $60–200/hr.
  - The best on-target finds are document-intelligence roles and Israeli FB "looking for an
    AI / invoice-automation developer" posts.
  - The scorer also passes some off-domain 6s (marketing ops, Japanese language lead).
- **Mercor fetcher** (`fetchers/mercor_fetcher.py`): public `listings-explore-page` JSON with
  rate, hours/week and eligible countries.
  - It keeps Israel-eligible listings only. The 35+ h/wk ones gate as full-time.
  - First dry run: 202 eligible → 1 pass (ML Expert, $150–200/hr, 20 h/wk).
- **arbeitnow** is in `STRONG_DOMAIN_SOURCES`: the strong term must be in the header
  (title/types/tags). Replayed over 30 days, passes drop from 2,565 to 95, and the
  Document-Intelligence winner is kept.
- **F5Bot** (`f5bot.com`, free): its Reddit/HN keyword-alert mails are parsed by
  `email_fetcher._parse_f5bot`.
  - Hits are labelled `r/<sub>` / `hn`, and only hits matching ENGAGE are kept.
  - **Waiting on Or to sign up**; account creation can't be automated. Keyword list below.
- **Queries:** 4 Hebrew/English FB intents copied from the winners, 6 FB groups that produced ≥5
  leads but were not in config, and 2 Reddit searches (document AI, AI-training contracts).
- **Phone:**
  - The USB link dropped around 22:05, and every pass since then has failed.
  - `wa_phone.py --wifi-setup` (cable plugged in) enables Wi-Fi adb as the fallback link
    (`.adb_wifi`, gitignored).
  - An empty dump now checks the link and reports "phone disconnected".
  - 22:20, after the replug: Wi-Fi adb set up (`192.168.x:5555`). Every dump then failed with
    `could not get idle state` (an error printed on stderr, which the code didn't read, so the
    message was empty). HOME + relaunch didn't clear it; `am force-stop` did. `dump()`'s last
    retry now force-stops WhatsApp, and the message includes stderr. A pass then read 9 messages
    (5 full-time, 3 dup, 1 offtopic) and joined 1 group.
  - The local DB had 17 cloud `error` leads (scoring quota). They were requeued and scored by
    Ollama: 5 pushed. Only the micro1 AI-training gig was real; 3 discussion posts got a 6.
- **Probed and rejected:**
  - freelancermap: the RSS is a 404 and the listings render in JS.
  - PeoplePerHour: listings are login-walled.
  - Ashby boards of Mercor/Surge/Handshake: staff roles, not gigs.

### F5Bot keywords (add after sign-up)
`hiring computer vision`, `need OCR`, `computer vision freelancer`, `YOLO developer`,
`opencv developer`, `document extraction`, `invoice OCR`, `hiring machine learning engineer
contract`, `looking for ML engineer`, `image processing freelance`, `defect detection`,
`video analytics developer`, `data extraction freelancer`, `AI automation developer`,
`document AI`.

## 2026-10-22: no full-time posts on Telegram, even as prospects

Or: "you still sending me full time". The gate was right (every WhatsApp job card was
`gate_full_time`), but `outbound.capture()` turned the in-domain ones into morning
"pitch contract capacity" prospects, so Railvision / Inspira / SmartShooter job posts
still reached Telegram. New flag `OUTBOUND_FULLTIME` (default **0**): `pipeline.ingest`
no longer captures them, `backfill()` is a no-op, and `outbound.pending()` hides the
full-time prospects already queued (2 left in the table, untouched). Agency and
funding-news prospects still go out.

## 2026-10-22: WhatsApp - more RELEVANT groups, not more groups

Measured first: the 38 joined groups had produced **0** passing leads (job boards are
all full-time; most communities never posted). So the fix was relevance, not volume.
Web research (3 agents; WebSearch + directory crawls) found ~60 new live invites where
work is handed out: GenAI Israel's **Jobs/Freelancers** groups (linktr.ee/llm.org.il),
Vibe Coders IL / Base44 IL (non-devs who need an engineer), automation-freelance groups,
Israeli founder/business-owner networks, and global founder / AI-builder groups.
- `wa_phone.py --add-targets FILE` queues them at priority -3000 (ahead of the hunt's
  tier-C list); Israeli first, global +100 after. All recorded in `wa_research_links.txt`.
- `wa_night.py`: `IL_DIR_SEEDS` (linktr.ee/llm.org.il, klicky index ~950 invites,
  igroupsil hi-tech/work categories, grouphub searches) for `all` and `client` focus.
- `--select --more N` (workflow input `more`) sends N extra groups not already on the list.
- Join-all is ON (cap 50/day); ~100 targets queued -> ~2-3 days to work through.
- Note: two agents checked invite pages from this machine's IP until chat.whatsapp.com
  rate-limited it (web previews only; not the phone app).

### 2026-10-23 - WhatsApp: the night hunt aims at work-passing groups, phone joins daily

Measured: 43 joined groups, 50 messages read, 38 gated full-time + 11 off-topic, **0 leads**;
94 joins still waiting for admin approval, 53 dead links.
- `wa_night.py --focus auto` (workflow default): slices rotate client/all/client/cv. New
  client queries (GenAI jobs/freelancers, vibe coding, Base44/Lovable, Claude Code/Cursor/MCP,
  AI agents, העברת עבודות). Hub pages (linktr.ee / lu.ma / meetup) seen in any page or stored
  post go to the front of `surf_dirs`' queue. Local dry run: 1,037 invites + 55 hub pages.
- Rubric v2 (`LLM_RUBRIC_VER`): full-time job boards = 0, builders/founders/freelance = 3;
  the pool is re-rated once. `select_top` keeps LLM >= 2 only (no padding with 1s).
- `wa_phone._sheet_ok` vets every target's join sheet (`WA_JOB_BOARD_TITLE_RE`,
  `WA_FT_ONLY_SHEET_RE`); 13 of the 43 joined titles would now be skipped.
- Join-all re-arms on each new night list (`WA_JOIN_ALL_AUTO`); invites pasted in
  work-passing groups queue at priority 500.
- Fixed `WA_BUYER_GROUP_RE`: `אוטומציות?` never matched the singular "אוטומציה".
- **Re-check on 2026-10-30:** heartbeat "best 7d" should show pushes from the new groups.

Same day, later:
- **Cloud LLM was dead.** OpenRouter's `minimax-m3.1-flash:free` left the free tier and
  `nemotron-3-super:free` still 404s, so the 05:50 select rated 0 groups and sent 12 job boards
  and student groups, and cloud leads were stored unscored. Now `nemotron-3.5-super-vl:free`
  (reasoning model: `min_tokens` 4000 in `LLM_PROVIDERS`, empty content = next provider), with
  `gemma-4-31b-it:free` as backup. `llm_pass` rates at most 12 × 30 names a night (a 60-name call
  takes ~200 s and the free tier is ~50 calls/day). Without an LLM rating, `select_top` needs a
  work-passing word in the name (`_name_ok_without_llm`). "מנהלי פרויקטים" / "project managers"
  no longer count as freelance. Student and course names are now noise.
- **2020 Facebook posts reached Telegram.** `facebook/search` gets no post date and DDG returns
  old posts. Now `df=m` (past month, `FBSEARCH_DATE_FILTER`), and nothing older than
  `PUSH_MAX_AGE_DAYS` (21) is pushed, whatever its score.
- **Phone unreachable alert** (`adb connect ... timed out`): a dead Wi-Fi link no longer
  crashes the pass; the alert says to plug USB in, and a USB pass re-arms Wi-Fi adb itself.
- **Cleanup / efficiency pass:**
  - Cloud scoring: `_openai_chat` retries a 5xx once, then parks that provider 10 min
    (the primary 502'd for a whole run and every lead paid for it). Third model added:
    `nemotron-3.5-lightning:free` (gemma's free endpoint is upstream-429 most of the day).
  - `JOBS`: linkedin/reddit/reddit_search moved after the cheap fetchers (cloud: ~26 min sooner).
  - `wa_loop`: no 5-min burst passes once the day's 50 joins are used (it ran a 107s screen-on
    pass every 7 min all evening). Restarted wa_loop to load it.
  - Fuzzy dedup reads only the 1,500-char prefix with a rapidfuzz cutoff: identical verdicts on
    300 real posts, ~18% faster. `agent.log` (5 MB x 2) and `wa_pass.log` (5 MB + .1) rotate.
  - Untracked 3 stray `scratch_*` files from the public repo; old local exports moved to
    the gitignored `archive/` (nothing deleted).
  - 2026-10-24: Gemini timed out on every call of a cloud run; the error escaped `score_lead`,
    so each lead cost ~2 min and was stored as `error`. Gemini now parks 10 min on a
    network/HTTP error and the lead goes to the OpenRouter chain.
- **Why WhatsApp gave 0 leads (2026-10-24): the reader barely read.** 2 reads today, 3 yesterday.
  (1) Each pass started mid-list (WhatsApp keeps the scroll position; scroll-to-top gave up after
  10 swipes or one look-alike dump) and only scrolled down, so groups with new messages - at the
  top - were skipped. Fix: force-stop WhatsApp before reading; a fresh process starts at the top.
  (2) 24 approved join requests (Base44 IL, TESTAIMND AI automation freelance, RiseHub, הרשת
  העסקית...) stayed 'requested' forever: once you are a member the invite opens the chat, not the
  sheet `recheck_requested` looks for. Now read_pass marks them joined when their name is in the list.
  Not handled yet: community sub-groups show under the community's name in the list.
- **New WhatsApp reader (same evening):** watermark diff per group, invite-link opening,
  notification harvest (`wa_notify.py`), senders + wa.me numbers (every earlier WhatsApp lead had
  lost them), deleted-message placeholders skipped, unreachable groups remembered 24h.
  Measured: pass 1 read 163 new messages from 50 groups (the old reader: ~2/day); pass 6 walked
  1 list page, opened 2 groups, 75s (was 12 pages / 46 groups / 882s). The gate is right about
  the chatter (sampled 40 off-topic: student Q&A, discounts, plugin talk), so the lever now is
  which groups we are in. Open: 11 groups (mostly community sub-groups with reset links) are not
  reachable; "קרא עוד" tap not built (0 seen; notification copies are whole).

## 2026-10-25: the join list ran dry - find relevant groups, join ~50/day at a human pace
- **Joins stopped (0 on 10-25):** the night list went 50 -> 12 -> 12 -> 8 -> 0. Pool 2,143 live,
  360 rated a night, 0 selected: the strong names were all tried, directory seeds were read once
  ever, and a name the LLM left out of its reply was stored as 0 forever. Since 10-20 every message
  that passed the gate came from founder / AI-builder / work-passing groups; general tech chats
  and job boards: 0 of ~200. **Or: relevant only, up to 50/day** (fewer on a thin day).
- **wa_night:** omitted names stay NULL (re-asked), 60-name LLM batches (~600/night), directory
  seeds re-crawled every 7 days (kv `wa_night_seed_at`), queue/done trims keep arrival order
  instead of alphabetical, +15 client-side queries.
- **wa_phone pace:** see CLAUDE.md (10-18 min gaps, breaks, 42-50 cap, <=12 sheets/h, throttle
  screen -> 24h stop + 2 half-cap days, post-join chat visit). Simulated: 45-50 joins 08:27-22:29,
  min gap 10 min. `wa_loop` now sleeps until `next_join_at()`. Join-all re-arms on any untried target.
- **Descriptions:** each joined group's description is read once (3/pass) for invite links.
- **Communities (probed, not built):** the Communities tab -> community header shows
  "קבוצות שזמינות להצטרפותך" rows (`name`, status "בקשת הצטרפות", no invite code). Our communities
  are off-target (IITM cohort, AgTech, Coding, Modiin Tech, משרות מהבית, ACM) - build the
  tap-to-request flow once a good one (e.g. GenAI Israel) is joined.
- **Hand research:** 3 web-research agents (work-passing IL, founders/business owners, AI
  builders/CV) -> `wa_phone.py --add-targets` (priority -3000), codes appended to
  `wa_research_links.txt`.

## 2026-10-26: join backlog 62 -> 193

- **The phone was unplugged 08:55-19:44**, so only 1 join happened that day. `wa_loop` retried every ~80 s while it was unreachable. That is harmless, but it is log noise.
- **Second research round:** 3 agents found 211 links, and 140 relevant ones were queued with `--add-targets`:
  - Israel business and founder groups, including the IT chamber's Data & AI, digital health and smart-industry groups;
  - AI and industry communities;
  - international founder and AI-builder groups (INSEAD AI, Data & AI Product London, AI Underground Dubai, Networx London and others).

  Dropped: running clubs, French/Spanish/Portuguese groups, course groups and event-only groups. The codes are in `wa_research_links.txt`. The names are in the gitignored `whatsapp_research_2026-10-26.txt`.
- **No public WhatsApp groups exist** for CV, medical imaging, drones, agritech, GIS or BI. Those communities are on Meetup, Discord and Facebook only.
- **New night surface `israelgroups`** (weekly): reads `israelgroups.com/data/groups.json`, keeps names with a work or AI word, and drops junk categories and teacher groups. Only about 7 of 2,746 WhatsApp groups pass today, so it exists to catch future additions. The research round had already taken the good ones.
- **Best research sources:**
  - Meetup group descriptions, via its GraphQL search;
  - Luma event descriptions and calendars;
  - linktr.ee pages;
  - the community pages of israel-it.org (the Israel Chamber of Information Technology).

## 2026-11-04: phone back after 38 h, join queue refilled, WhatsApp push noise fixed

- **Outage:** the phone rebooted (~08:57 on 11-04), which killed Wi-Fi adb. It was unreachable from
  11-03 05:59 to 11-04 19:57. Or plugged USB in. The first pass read the backlog (443 new messages from
  54 groups, 1 join) and restored Wi-Fi adb at 192.168.1.167:5555 by itself. None of it scored high.
- **The join queue had been empty since 11-01.** `whatsapp_top50.md` said "0 groups". Night select runs
  failed their LLM pass 6 of 7 nights: Gemini 429, and the OpenRouter free quota (~50/day) was already
  spent by cloud lead scoring at 03:48 UTC. On the one night it rated (11-03, 420 names) it still
  selected 0. The cloud pool (2,379 live) is the tapped-out tail; fixing the quota would not refill it.
- **Research round 3** (3 web agents): 137 new links. 94 were kept after dropping WordPress/Elementor
  chats, founder social clubs and 11 of 15 near-identical US "AI for business owners" Meetup chats
  (4 kept as a quality test). They are queued with `--add-targets`. Best: "מפרילנסר לסוכנות" (AI/automation
  freelancers swap clients), Fusion VC AI Builders, Hebrew vibe-coding groups, AIL tracks
  (finance & law, healthcare, product), AI Finance Transformation (CPAs/CFOs), Microsoft Data Analysts
  Club TLV, LangTalks, Agentic Founder, Pitch Network London. Join-all is ON. Codes are in
  `wa_research_links.txt`, names in the gitignored `whatsapp_research_2026-11-04.txt`.
  - Productive sources: podcast RSS show notes (via the iTunes search API), YouTube descriptions,
    linktr.ee (webcreators, ail.community, fusionvc), Meetup event chats, Luma host profiles,
    WordPress `wp-json` search on organisation sites.
  - **Home IP got YouTube "unusual traffic" + Linktree 429** near the end. Run future YouTube scraping
    in the cloud.
  - Two names in `whatsapp_research_2026-10-25.txt` are wrong: `DqJbhE8EKCA7vjLvosI9dx` is a TESTAMIND
    n8n *course* group; `LeuNHdjrs9GHMi7QKukbLa` is Schooliner's announcement-only group.
- **Yield check (10-21 → 11-03):** WhatsApp read 2,328 messages. 10 were pushed and **none was a real
  lead**. Only 1 real freelance ask was seen (a Power BI freelance request, scored 4).
  Two noise paths are fixed:
  - **Question path:** all 17 `question` verdicts were announcements with a '?' (hiring ads, webinar
    and meetup promos, articles, a lecturer's self-promo, a riddle), and 4 were pushed at 7-8. New
    `QUESTION_BLOCK_RE` + 600-char cap block 13 of 14 announcements (the other 3 are one-liners scored
    1), while real OCR/YOLO questions still pass. 2 cases were added to `test_gate.py` (32/32).
  - **qwen2.5:7b wrote `why`/`angle` in Chinese/Korean** on Hebrew input. The language rule now sits at
    the end of the user turn, and any field containing CJK is dropped.
  - **Freshness +1 no longer lifts `full_time`** over the push line (two full-time 5s had become pushed 6s).
- **Next check (~11-11):** did the research-round groups produce anything ≥6 that Or rates `good`?
  If not, WhatsApp joining has had a fair test; stop spending research rounds on it.

- **Same night, part 2: Reddit moved home + exposure.**
  - Measured: Reddit = 47 of the ~80 leads >=6 in 30 days (32 from sitewide search), but anonymous
    Reddit gives ~1 request per 10-20 s window from any IP, home too. The cloud's 7x/day bursts of
    19 feeds were mostly 429s and cost 13-17 min a pass.
  - Now `reddit_loop.pyw` (Startup folder) trickles one feed a minute from home: every feed every
    ~25 min, all day. Heartbeat repo variable `REDDIT_HOME_AT`; the cloud skips Reddit while it is
    fresh and takes over if the PC is off.
  - +5 search angles (opencv/pytorch/image-gen, dashboards/Power BI, MVP/POC, scraping,
    robotics/drone/satellite/medical imaging): 24 feeds in the rotation.
  - Exposure drafts sent to Telegram for Or to post himself: HN "Who wants to be hired?
    (November 2026)" (item 50338726) and a weekly r/forhire [For Hire] post. The links are
    placeholders; nothing was invented about past clients.
  - +4 direct subs: the subs behind sitewide search's >=6 hits since August: r/mljobs (6/60),
    r/menajobs (6/76), r/aijobs (2/14), r/freelances_forhire (3/8). 27 feeds, about 27 min a cycle.
    r/mljobs pushed a remote EMEA "Computer Vision + Agentic AI" contract on its first read.
  - **r/freelance_forhire is dead** (404; its last post in the DB is from 2026-07-16), so it was removed.
    The trickle now steps past any non-429 error instead of retrying it forever.
  - `sync_cloud`: the cloud DB artifact is **262 MB**, and it was re-downloaded every 20 min. Now one API
    call checks the newest `leadsdb-*` name and skips if it was already merged (kv `cloud_sync_artifact`):
    0.6 s instead of ~10 min.
  - Measured and rejected:
    - **Bluesky** search: `api.bsky.app` works logged-out, but there is about one niche client ask per
      few months.
    - **Mastodon** #hiring/#freelance: 720 posts, 487 pass the gate, almost all recruiter bots and
      full-time jobs; the contract-AI part duplicates Mercor.
  - r/computervision help posts ("we have a YOLOv8 project and hit a wall") get pushed at 6. They
    are not hiring posts, but they are businesses with a problem in Or's niche, so they were left in.
  - **Check ~11-07:** r/ leads >=6 per day vs the 30-day baseline (~1.6/day), and cloud
    leadagent pass time (should drop by ~15 min).

## 2026-11-05: full-time jobs still reaching Telegram (Or: "still i get full time jobs")
- Pushes in the 3 days before: one company role ("Product Engineer, CV + Agentic AI", a ~130-person
  company) went out 3 times at 6-8, and a WhatsApp "Level: Senior" job card at 6. Neither post says
  "full-time", so `FT_RE` never fired. The model's reasoning even said "is full-time", but it filled
  `work_type=contract`.
- Fixes, each replayed on the 98 leads >=6 from the last 30 days:
  - **Gate:** `EMPLOYEE_AD_RES` looks for 7 sections of a salaried job ad: about us,
    responsibilities, requirements, benefits, company size, salary, seniority level. Two or more,
    with no FLEX term, gives `gate_full_time`. It gated 4 of the 98. One of them was a weekend gig
    (8-12 hours/week) that slipped only because FLEX lacked "hours/week" and "weekends"; both are now
    in FLEX, so it passes again.
  - **Scorer cap:** `scorer.enforce_full_time` caps the score at 3 when `work_type=full_time` or when
    the model's own reasoning calls the role full-time (`FT_CLAIM_RE`, with negation checked). It hit
    3 of the 98, all full-time.
  - **Freshness:** the +1 is no longer given to `unclear` either. That removes 16 pushes in 30 days,
    14 of them noise: discussions, self-promos, job ads.
  - **WhatsApp:** `hiremetech.com/job/` and `Level: Senior` cards are now job cards.
  - **Dedup:** Reddit uses an exact title match over 7 days. The fuzzy pass sees only the newest
    400 rows, about 4 h at ~2,300 rows a day, so cross-posts were pushed again.
- **The trickle stalled for 6 h (08:06-14:11).** A cloud sync that merged new leads then scored up
  to 300 of the 6,086 unscored backlog with Ollama, inline, in the single-thread loop. That scoring
  now runs on a background thread.
- `test_gate.py`: 35/35, with 3 new cases.
- **X-Place removed** (Or: they want him to pay to register). The fetcher and job are deleted, and any
  `xplace.com` link reshared in a group now gives `gate_paywall`. The 149 stored X-Place leads were
  marked `gated_out`. `test_gate.py`: 36/36.

## 2026-11-08: no money yet (Or: "still i didnt earn anything") - the gap is acting, not finding
- **Funnel, 30 days:** 125 leads >=6 (~4/day, 30 at >=8), 69 Telegram pushes in 14 days. But
  0 feedback replies, 0 Reddit replies (no Reddit API creds in `.env`), 0 of 43 outbound drafts
  marked contacted. Discovery works; nothing was being sent.
- **Outage:** `reddit_loop` was dead 2026-11-06 06:08 -> 11-08 12:47. A `database is locked` job
  error hit the same lock inside `run_job_safe`'s Telegram-alert block, escaped, and ended the
  process. The alert is now guarded (rollback + try), and `reddit_loop.pyw` restarts the loop if it
  ever dies. On restart the cloud sync brought 2,688 leads home.
- **`gate_ai_training`:** 45 of the 125 were the same AI-training pools (Mercor, micro1, Alignerr,
  DataAnnotation, Outlier, Mindrift) reposted by referral hunters. `AI_TRAINING_RE` gates them on
  every source except `mercor`/`braintrust` (original listings). The replay had 0 false hits. Or
  joins the pools once; the profile and list are in the gitignored `talent_networks.md`.
- **Advice cap:** `scorer.enforce_advice` caps at 4 when the model's own summary says the post seeks
  advice/a library/a repo, unless it is backed by a budget or the text says hire/pay/budget
  (`_PAYS_RE`, which skips "frame rate" and "pay attention"). 4 of the 125 hit, all of them
  discussions. A matching rule was added to the rubric.
- **Chinese summaries:** qwen wrote 4 summaries in Chinese on Hebrew WhatsApp posts. The Ollama
  prompt now ends with an English-only note. If CJK still appears, the lead is rescored on the
  cloud providers; failing that, it is marked unverified and capped at 5.
- **Pitches use Or's real CV** (Juganu, Bright Machines, Autotalks; source
  `Desktop/Or/Me/CV/new/Or Zilberberg - CV.docx`) and end with the portfolio link
  (`config.PORTFOLIO_URL`).
- **Portfolio:** https://orzil.github.io (repo `orzil/orzil.github.io`, source
  `freelance/portfolio/index.html`). Every claim on it is from the CV; it shows no phone number.
- **Agency email drip (`agency_mail.py`):** 13 good-fit Israeli CV/ML consultancies, each
  hand-personalised from its own site, queued in the gitignored `agency_outreach.jsonl`. The emails
  go from Or's Gmail over SMTP with the IMAP app password: Sun-Thu 09-16 IL, up to 4 a day, at least
  50 min apart, one per company ever (kv `agency_mail_sent:<addr>`). Each is copied to Telegram. It
  is a loop-only job in `reddit_loop`. The kill switch is `agency_mail.py --off`. Of the 39
  agencies, 34 publish an email; 24 are weak fits and 2 are dead (the scratch research isn't kept).
  The sent folder showed no prior mail to the 13. Note: the separate `find_business` project also
  sends cold emails (to factories) from the same Gmail.
- `test_gate.py`: 41/41.

## 2026-11-11: AI-training pools researched; WhatsApp relevance measured
- **Pools, researched for Or before he spends the time** (reviews + our own data): the pay is real
  but irregular. Passing the AI interview does not guarantee work; projects stall or pause, and
  rates are cut after acceptance (Glassdoor, Trustpilot, parailabs). Mercor: 316 listings open to
  Israel in 60 days, ~2 fit his profile (130 were 40 h/week). Alignerr: a "Computer Vision & ML
  Expert" role posted for Tel Aviv. DataAnnotation: reportedly US/CA/UK/IE/AU/NZ only, so skip.
  Or's decision: Alignerr + Mercor go on his to-do list.
- **Agency emails:** 8 of 13 sent by 11-11; SagivTech answered "not relevant right now".
- **WhatsApp, 21 days:** 138 groups posted 5,255 messages. 13 were scored >=6 and **0** of them were
  real freelance work (talks, a free Zoom, salaried ads, a freelancer's self-ad, chat). There were
  18 Telegram pushes from WhatsApp, all noise.
  - **Gate:** Hebrew recruiter ads count as employee-ad hits (`לחברה מובילה`, `דרוש.ה`, `מוביל/ת`,
    `נדרש ניסיון`, `תואר ראשון`). `SEEKER_RE` gains `מחפש לקוחות` and agency showcases
    (`שסיימנו לאחרונה`). `NOISE_RE` gains Zoom/talk/video promos. The 30-day replay catches only
    those posts. `test_gate.py`: 45/45.
  - **Reading:** `_autoskip_codes` also skips dead weight: >=40 messages in 21 days with none
    scored >=5 and no question (`WA_DEADSKIP_*`). That is 12 groups (job boards, dev chat) and
    24% of all reading. A group is read again once it falls under the floor.
  - **Joining:** every known invite has been tried, and the night hunt has returned 0 groups for
    several nights. A web search found one fitting group, a WhatsApp group for tech freelancers
    (itconsulting.co.il), queued first. In-group invites are the only steady source left (61 ever).

## 2026-11-16 night: why the bot went quiet (Or: "barely see leads", "FB leads I didn't get")

**Measured first.** Pushes fell from ~5.5/day (11-02..11-11) to ~1.4/day (11-12..11-16).
Scorer and notifier were healthy (0 backlog, every >=6 pushed). The loss was upstream:

| Cause | Evidence | Fix |
|---|---|---|
| Reddit sitewide `search.rss` -> HTTP 403 since 11-10 22:09, silently | 500+ `r/search -> HTTP 403` lines/day; it was 45 of 149 leads >=6 in 30 days. www, old, `.json`, per-sub `restrict_sr` all 403 (probed) | 13 subs its good hits came from are read directly (`REDDIT_SEARCH_SUBS`, label `r/search`, title + domain filter). 30 straight failures of a feed now alert. App-only OAuth search is coded and switches on with `REDDIT_CLIENT_ID/SECRET` |
| Reddit gate tightened 11-13 (`c1c5bc3`) | 14 posts scored 6-8 now gate offtopic | Reviewed all 14: showcases and advice threads, none a paid ask. Kept |
| Nothing reads Israeli FB groups in real time | `FB_PUBLIC_ENABLED=0` everywhere; 0 group-post mails in Gmail in 60 days; DDG 202 on first query in 11 of 12 cloud runs since 11-11 | `facebook_notify_list.md` (30 groups, Or switches to "All posts" + account email setting). `_parse_facebook`: one lead per post link, `facebook/<group>` label, redirect-encoded links. Built on synthetic mails |
| Hebrew client phrasing died at the gate | 26 synthetic posts: "מי בונה בוטים", "בn8n", "פנו אליי בפרטי", "דרוש מתכנת בעל ניסיון" | Weak Hebrew domain list, request verbs, 4 seeker rules + 1 volunteer rule narrowed, `שותף`. 10 regression cases. Replay over 14 days: +3.4 passes/day, 0 good leads lost |
| WhatsApp: no new groups since ~11-06 | night select "leaving 720 unrated, selected 0" two nights; all targets tried | no-LLM fallback accepts the lead-producing profile; rating moved to right after quota reset; dead hub pages remembered; rubric v3 |
| WhatsApp phone offline 37% of 2 weeks | 157 h since 10-24; 400-620 failed passes/day at 80 s | backoff 5/10/20/30 min; one alert after 30 min, one on recovery |
| WhatsApp reading losses | list walk capped at 12 pages (45 of ~213 groups); leads dropped on a late phone error (35 on 11-13, 39 on 11-10) | cap 70; leads kept; "אתמול" rows need an unread badge; renamed groups re-learned; proven groups exempt from skip rules |

Also: `print_stats` printed lead summaries + URLs into the **public** workflow log; it now
stops before "top scored" in Actions.

**What works, by data (use this to aim discovery):** Reddit search; Israeli AI/data,
founder, SaaS and business-networking WhatsApp communities (freelance-named and job-board
groups: 0 leads); Israeli "דרושים"/freelance Facebook groups.

**Not done / unverified**
- Reddit API app: Claude in Chrome refuses reddit.com, so Or creates it
  (reddit.com/prefs/apps -> "script" app -> id + secret into `.env` and repo secrets).
- The FB mail parser has never seen a real group-post mail. First real one is the test.
- WhatsApp changes were tested offline with a fake phone only; watch `wa_pass.log`.
- No new WhatsApp invite links from web search (search engines do not index them);
  supply now depends on the fixed night hunt and in-group links.
- Telegram channels: 2 leads >=6 in 30 days from 51 channels; left as is.

## 2026-11-17: Facebook group mail wired end to end, nothing arriving yet

- **Reddit API app is not possible.** Reddit refuses self-service app creation
  (Responsible Builder Policy, approval needed). Dropped; the 13 direct sub feeds stay.
- **Or's side is done:** joined the relevant groups from `facebook_notify_list.md`,
  account email frequency "All", Groups email toggle on (about 11:00 IL).
- **Home loop reads Facebook mail every 5 min** (`email_fb` job in `reddit_loop.pyw`,
  `email_fetcher.fetch(only={"facebook"})`). The cloud read mail only 7 times a day. While
  the home heartbeat is fresh the cloud sets `EMAIL_SKIP_SOURCES=facebook`, so one post is
  not pushed from two DBs.
- **Measured at 14:45 IL: 0 group mails** in about 3.5 h (Gmail search and the 5-min IMAP
  pass agree; spam is not visible to either). The parser is still unverified on real mail.
- **Next:** check again on 2026-11-18. The log line to count is
  `Email: N Facebook mail(s) -> M post(s)` in `reddit_loop.log`. If a full day gives 0, this
  route does not deliver and the Israeli groups have no free real-time route.

### 2026-11-17 evening: quiet day diagnosed; WhatsApp names rated at home
- **Quiet day is supply, not a fault.** 1,077 posts read, 51 scored, 1 pushed (09:15 IL).
  r/jobboardsearch fell from ~1,350 posts/day to ~100; the feeds themselves are fresh.
- **WhatsApp backlog was stuck at rating.** 618 live names unrated in the cloud `wa.db`
  (free cloud LLMs time out or have no quota), select picked 0-4 a night, phone had no targets.
  Now `wanight.yml` uploads `wa.db.enc` (artifact `wadb-<run>`, 2 days), and the home loop job
  `wa_rate` (every 6 h, `wa_night.py --rate-home`) rates with Ollama and commits
  `whatsapp_rated.txt` (code + 0-3); every cloud run applies it to unrated rows.
  First run: 616 rated (504 / 59 / 30 / 23 for 0-3), select then picked 24.
- **Watch:** qwen2.5:7b ratings are unaudited. The phone's join-sheet check is the second filter.

### 2026-11-17 19:50 IL: Reddit RSS is gone
- Every feed (subs, front page, `rss.reddit.com`) answers **HTTP 404 with an empty Atom feed**
  since 19:50 IL, from the agent UA and a browser UA alike. `.json` is 403, the HTML listing
  is a JS shell with no posts, redditstatus.com says operational. Third-party blogs say Reddit
  announced the end of RSS for 2026-11-13 (not checked against a Reddit source).
- So there is **no keyless Reddit route left**. Reddit was about half of all leads >=6.
- Free routes that remain, both need Or: **F5Bot** keyword mails (`_parse_f5bot` is built,
  keywords are listed above; unverified that F5Bot still sees Reddit) and a **Reddit API
  access request** (Responsible Builder Policy).
- `email_fb` no longer alerts on a dropped Gmail connection (one false alarm today).
- **Fixed 20:53 IL: sub feeds moved to Arctic Shift** (free keyless Reddit archive). Measured:
  newest post 0.1 h old, bodies included, URLs identical to the RSS ones (16 of 22 r/mljobs
  posts were already in the DB by URL). Home trickle and the cloud `reddit` / `reddit_search`
  jobs all use it. Removed posts come with a title only. PullPush was tried too: 429.
- **Done 21:05 IL: 10 hiring subs added** after measuring ~75 candidates (newest 100 posts each,
  title filter + gate): gameDevClassifieds 2.75 passes/day, RemoteJobs 1.54, DevOpsJobs 0.24,
  remotepython 0.19, WebDevJobs 0.10, hiringcafe, jobbit, remotejs, n8n_ai_agents, AI_developers
  (<0.1 each). Not added: cofounderhunt (0.51, partnership posts), MachineLearning, Fiverr;
  startups / smallbusiness / vibecoding gave 0. Trickle is one feed per 40 s, 39 feeds, a
  round every ~26 min.
- **2026-11-18 morning:** Arctic Shift answered all night (702 feed reads by 09:17). The PC
  slept 09:17-09:54 and the home loop stopped with it.

## 2026-11-21: diagnosis (Or: "still very few leads", saw a relevant FB post by hand)

**The pipeline is healthy and the shortage is supply.** Cloud runs all succeed, 0 scorer errors, 0
backlog, and the 4-5 near misses since 11-18 are correctly off-niche. Leads >=6 over 14 days:
53 (Reddit 45, WhatsApp 5, others 3, **Facebook 0**, LinkedIn 0). Pushes/day 11-17..11-21:
4, 6, 0, 3, 3 (up from the 1.4 baseline, below early November's ~5).

**Every Facebook route is dead, so the post Or saw could not have been caught:**
- Scraping: off (`FB_PUBLIC_ENABLED=0`, Meta blocks GitHub IPs).
- `facebook/search`: DDG answers HTTP 202 on the **first** query of every `fbnight` run; 0 leads
  since 11-11.
- **Notification mail: does not deliver. Verdict reached.** In 4 days after "All posts" +
  account email "All", Gmail got 0 group-post mails (spam checked too). Only "you're now a member
  of..." mails arrived. Those are the 7 mails that parsed to 0 posts on 11-18.
- **Phone push (candidate 4th route):** the S9 has `com.facebook.katana` logged in to Or's
  account, and the Groups channel (`10%#$group%#$...`) is enabled at importance 5. Android's
  `post_frequency` shows 494 Facebook notifications on 11-19, 19 on 11-20, but none stay in the
  shade. A 25 min read-only probe (Sat 20:48-21:14 IL) saw 0 group posts. **Running until about
  15:15 IL on 11-22:** a detached logger (`%USERPROFILE%\fb_notify_probe.py`, pid 16096) polls
  `dumpsys notification --noredact` every 60 s into the gitignored `fb_notify_probe.log`. If group
  posts appear there, build `fb_notify.py` like `wa_notify.py`: read the shade only, no taps,
  nothing sent to Facebook.
- The 11-18 "Did you publish this ad?" security mail is Or's own ad: the phone shows it as
  approved for his own page. It is not a compromise.

**Or's example would have been buried even if it had been read.** The post was a one-line ask
for someone who can build a voice AI agent for businesses, from the group `1027511938680919`
(דרושים בתחום Ai בינה מלאכותית). Or: "not classic but I could do the job". The gate passed it; qwen2.5:7b scored it
**2**, reasoning "no budget, vague scope". The rubric's profile had no AI agents or automation.
- **Rubric:** the profile now covers AI agents, chatbots (text and voice), LLM integration,
  RAG and n8n/Make/Zapier. The 7-8 band covers "a business asking for someone to build one".
  A new hard rule says a short "who can build..." ask in a group is a lead, and a missing budget
  or scope there does not lower the score. Alone this moved the example 2 -> 4.
- **`scorer.enforce_client_ask`** (the mirror of `enforce_advice`): a <=700-char post on
  facebook/whatsapp/telegram/r that matches `config.CLIENT_ASK_RE` + `AI_BUILD_RE` is floored at
  `CLIENT_ASK_FLOOR` (6). It is not floored when the model says offer, seeker, full-time,
  location, equity, advice or unpaid, when it says the work is unrelated to his skills, or when it
  flags low pay and the post names a sum. Invented "crowded" / "may be filled" flags are ignored:
  the 7B model produced both for the one-line example.
- **A/B on Ollama, old vs new (69 posts):** example 2 -> 7. Short asks with >=6: 1 -> 4 of 8.
  Noise: 0 of 30 crossed 6 (mean 1.2 -> 1.8). Good leads: 6 of 15 >=6 both ways. Re-run on the
  final code: example 6 and 7, the AI-startup marketer false positive 2 and 2, Copilot-Studio
  agents ask 7 and 7. A 30-day replay of the floor on stored scores lifts 2 posts.
- **Supply is still the cause.** In 30 days only 8 short "build me an AI thing" asks reached the
  scorer from all direct channels, and the gate killed 5 more, all correctly. These posts live in
  Facebook groups, which nothing reads.
- `reddit_loop.pyw` was restarted (pid 49500) so the home loop loads the new scorer. `wa_loop`
  spawns a fresh process per pass. **The cloud gets it only after a push.**

**Or's groups ranked** (read once from facebook.com/groups/joins in his Chrome, no clicks
inside groups): 74 joined + 4 pending, 31 relevant, written into `facebook_notify_list.md`
(tiers A-D, plus the 14 listed groups he is not in).

**2026-11-22: actual settings, read in Or's Chrome** (Joined → Manage notifications, read and
Cancel, nothing saved). Or believed he had set them all.
- In-app **All posts: 9 of 30**: `458346604817578`, `1502756793303704`, `freelance.hightech`,
  `216499291720732`, `1920854911477422`, `482067651607538`, `israelaiorg`,
  `startups.investors.entrepreneurs.mentors.founders`, `1831991027038183`.
- **Highlights: the other 21**, including `1027511938680919` (where his voice-agent example was
  posted), `cladue`, `1129872654348077`, `367262456327`, `freelancersnetworkingIL`,
  `1266824747259615`, `automationisrael`, `MDLI1`.
- **All 21 switched to "All posts"** on Or's go ("do all by yourself"): saved, and a reload
  re-read 4 of them as All posts. Facebook does not seem to revert it, so the earlier
  Highlights were most likely never saved.
- **Push is "Highlights" on all 30, and nothing else exists.** The desktop dialog and the
  Android app (checked on the S9 12:22, nothing changed) both offer push only as נבחרים / Highlights
  ("suggested posts") or כבוי / Off. Phone push will never carry every group post.
- **The in-app bell does carry them.** facebook.com/notifications at 12:25 listed group posts
  as "Now in <group>: "<first ~50 chars>..."", 3-6 min old, from the groups on All posts (some
  of the 9 older ones going back 6 days). This is the only real-time feed of Or's groups. It is
  readable only inside Or's logged-in Facebook (browser or app), which the "never automate Or's
  Facebook account" rule forbids. Or decides. Candidate if he says yes: the S9 opens the app's
  notifications tab every ~10 min, dumps it read-only, and ingests group + snippet (no URL in
  a dump).
- **The probe was blind.** The S9's USB link dropped, and the probe ran `adb -s <USB serial>`
  only, so it failed silently after its 21:16 start. The shade read once over Wi-Fi at 09:33
  still held only the same 4 non-group notifications. The probe now falls back to Wi-Fi and was
  restarted for 24 h (pid 14340, until about 09:34 on 11-23).

**2026-11-22: research + desktop-push test** (report, local only and git-excluded:
`reports/Facebook group posts real time.md`). No official API, RSS or scraper route reaches
private groups; the mbasic scrapers are dead; stealth browsers have no Facebook record. Top
no-risk candidate was desktop Chrome push read from Windows. **Tested and dead:** Chrome
already had facebook.com push allowed and Facebook's "Chrome push" on (Windows had Chrome
toasts off, but Chrome's own `Platform Notifications` store records every push it gets).
Since ~11-17 it holds ~590 Facebook pushes: page/Instagram comments and "you are now a member"
notices, **0 group posts**. Desktop push follows the same per-group Highlights/Off setting.
Remaining route (needs Or's yes, bends the no-automation rule): an unpacked MV3 extension in
his own Chrome watching one facebook.com/notifications tab (~190 loads/day, kill switch on any
checkpoint).

**2026-11-22 18:15: bell reader live (TEST).** Or said "test it" and loaded `fb_bell_ext/`
unpacked in his Facebook Chrome profile; `fb_bell.py` receives on 127.0.0.1:8765 (log
`fb_bell.log`, `--stats`). First load: 14 entries 16 s after install, newest 1 min old, 11 fresh
ones gated/scored, none ≥6. Learned: `multi_permalinks` is a comma list of post ids (newest
first; the snippet is the first post's), and "has N new posts." entries carry no text, so they
are logged but not ingested. Snippets are only ~50 chars. **Live confirmed 18:28:** a post 1 min
old arrived in the open tab with no reload (an ad, gated); the re-sent old ones deduped by URL.
An entry whose age label did not parse is now treated as fresh when unread (one was dropped).
**23:10 night prep:** `FRESH_MINUTES` 60 → 24 h (no reloads 23:30-07:00, so the morning reload
is the night's catch-up; an 8 h old entry also arrived live). Entries ending "22m · 1 reaction ·
9 comments" now parse (age + snippet, `_TAIL_RE`). PC sleep is "never" on AC and DC. A
tonight-only watchdog (scratchpad `fb_bell_watchdog.ps1`, log `fb_bell_watchdog.log`) restarts
the receiver if port 8765 closes, until 09:00 on 11-23. `--score-test` on a one-line Hebrew
"who can build an AI agent for my business" scores 7.
**Night 11-22→23:** ran unattended. 62 live entries and 16 on reloads; 6 scored, 21 gated, 29
dedup, 0 ≥6 (nothing relevant was posted). Live entries kept arriving at night with no reload
(00:32, 06:24). The phone probe ended with **0 `ch=group`** in ~24 h: the phone-push route is
closed; the bell reader replaces it.

## 2026-11-24: two Claude-group asks missed (Or: "I should get them 1 minute after they're on air")
Or pasted two posts from group `670451298474859` (4 h old): a business owner seeking a private
tutor for Claude lessons ("מחפשת מןרה פרטי לכמה שיעןרי קלוד", typo hers) and one seeking a
Claude expert for hands-on setup in his business ("לא קורס אינטרנטי"). Neither is in `leads.db`.
Five causes, all measured:
1. **The bell reader read only the newest post of each bundle** (first guess "group not watched"
   was WRONG: Or's screenshot shows the group already on "All posts"; `670451298474859` is almost
   certainly `cladue`'s numeric id). Facebook folds a group's new posts into one bell entry
   (`multi_permalinks` = 2-5 ids) showing only the newest post's snippet, and updates that entry
   IN PLACE (same `notif_id`). The receiver keyed on `notif_id`, so every update after the first
   was ignored, and the content script's change signature (ids only) did not even send it. 51 of
   87 text entries in 2 days were bundles. A `cladue` bundle of 4 posts ("5h", newest = a learner
   wanting a course, gated) re-surfaced only after a receiver restart, and the two asks sat in it.
   **Fixed (0.2.1):** the key and the signature carry the post list; posts that came without
   text from the 25 client groups in `config.FB_BELL_LINK_GROUPS` (tiers A-C) go to Telegram as
   one "👀 new posts, no preview" message per batch with bare links, skipping any post already
   stored or already sent (kv `fb_bell_hidden_ids`).
2. **Laptop asleep or offline 09:12-14:35.** Sleep via the Start menu ("Application API"), woken by
   the power button at 10:06 and 11:27 with no home Wi-Fi seen (no WLAN connection attempt; DNS
   failed throughout), asleep again 10:31 and 12:01. Every home reader was dark 5h20m. Not a
   power-setting problem (idle sleep is already "never"), so the settings were left alone.
3. **Wake race.** The extension reloaded the tab 7-12 s after each wake, before the network was
   up; the tab sat on Chrome's error page until the next alarm (33 min lost after 14:35).
4. **Scored too low to push.** On the ~50-char bell snippets the live scorer gave 4 and 3. The
   client-ask floor missed both: `AI_BUILD_RE` had no Claude/ChatGPT/Gemini, `CLIENT_ASK_RE` no
   tutor/consultant/mentor ask, and "בClaude" defeats `\b`.
5. **Full text killed as a course ad:** "לא קורס אינטרנטי" matched `NOISE_RE`.
**Fixed:** `CLIENT_ASK_RE` + `AI_BUILD_RE` widened; `NEGATED_NOISE_RE` blanks "not a course"
before `NOISE_RE` and in the floor's summary check; the rubric says paid 1:1 lessons/setup of an
AI tool for a business is a lead (6-8) and a cut snippet is not "vague scope"; an "equity" flag
blocks the floor only when the post hints at equity (qwen invented "equity only" on the lessons
ask). After: both snippets gate `pass` and score 6 → push. Replay of the floor over 30 days lifts
3 of 3,716 stored scores. `test_gate.py` 73/73 (new: 4 gate cases, 6 client-ask floor cases).
**Bell reader 0.2.0:** every reload waits for the content script's `loaded` and retries at 1, 2,
4, 8 min (only when the page never arrived, so no extra Facebook loads); an install/update
reloads the bell tab (the old content script is orphaned otherwise); the extension self-updates
when `fb_bell_ext/manifest.json` on disk is newer (receiver `GET /ext-version`, at most once per
6 h). The receiver sends one Telegram line when the page comes back after >45 min dark inside
07:00-23:30 (`fb_bell_last_ok`/`fb_bell_dark_pending` in kv). Receiver restarted; Startup
shortcut `AgentLead FB bell.lnk` added, so it survives a reboot. **Or must click reload on the
extension once** (chrome://extensions) to get 0.2.1; later versions load themselves.

### Next session
- Confirm 0.2.1 is loaded (`fb_bell.log` shows `heartbeat loaded n=`), and that the first wake
  after a sleep shows `retry1` then `loaded`, not a 30-45 min gap.
- When the laptop leaves the house nothing at home reads Facebook. The only always-home device
  is the S9 (WhatsApp phone); reading the bell there would need a browser that runs extensions
  or a uiautomator read of m.facebook.com/notifications. Or's call.
- After ~a week of the bell reader: count leads ≥6 from `facebook/*` vs. before. If the ~50-char
  snippet is too short to score, consider letting Or tap through from Telegram rather than
  opening posts automatically.
- Tune `_ollama_confirm` (drops some good group names).

## 2026-12-01: pushes unusable and irrelevant (Or: "didn't bring me 1 interview")
Or's complaints: WhatsApp pushes have no number, no link and no original text; bare-link
Facebook messages are all irrelevant; seekers offering themselves keep coming; and a paid
100-150 NIS/h Claude Code ask in `cladue` was never caught. Audit of the 165 leads pushed in
30 days: ~17 seeker self-offers, ~15 product launches/showcases, ~7 non-engineering jobs, and
**not one verdict ever recorded** (`verdict` NULL everywhere, `eval_cases.json` = `[]`).
Root causes and fixes:
1. **The push hid the post.** `notify_lead` printed the model's English summary. Now the
   original text comes first (700 chars), the summary is one italic line under it.
   WhatsApp: the number comes from a wa.me line, a number typed in the text (`05X`, `+972`),
   or the same sender's last message in the group that had one (the notification read path
   never sees numbers); the group links as `chat.whatsapp.com/<code>` (the code is in the
   lead url). A fuzzy duplicate's wa.me line is now appended to the stored copy.
2. **Gate holes.** `SEEKER_RE`: "Available for <words> ..." at a line start, `[ForHire]`
   (no space; also `reddit_fetcher._is_offering`), "taking up ... assignments", "20F
   looking", "looking for a freelance X project", "I can ... provide a fixed quote", "מחפש
   את האתגר". New `PROMO_RE` → `gate_promo` (we built / beta / free trial / early adopters /
   בנינו / גרסת בטא / למצטרפים הראשונים / חודשים חינם), unless the post asks for a person
   or names money (`PROMO_PAY_RE`; not the bare word "budget"). Bare "מחפש/מחפשים" is no
   longer hiring intent (it matched "מחפשת פרוטוקול" and "מחפשים עבודה?"): it needs who/what
   within two words. WhatsApp "מחפשים עבודה?" / "send me your CV" → employer ad (full-time).
   Every `r/` sub now needs `HIRE_INTENT_RE` (r/PythonJobs passed on a bare "freelance");
   "Looking for AI/ML engineer" (no article) added to it. 30d replay: of 160 leads ≥6, 53
   now gate out (25 offtopic, 11 seeker, 10 AI-training, 4 full-time, 2 promo); the only
   real ask it dropped (109118) is back via the `HIRE_INTENT_RE` fix.
3. **The scorer ignored its own "offers score 1-2" rule.** New `scorer.confirm_client`:
   before any push, one narrow question (buyer / employer / seller / other + engineering
   yes/no), Gemini → OpenRouter → Ollama. Seller caps 2, employer/other 4, buyer of
   non-engineering work 3. A direct ask naming an AI tool counts as engineering (qwen calls
   "Claude lessons for my business" not engineering). No answer = score stands. On 14
   audited bad pushes it caught 10; misses are 2 service-ad headlines and 2 bell snippets.
   Rubric gained promo (1-2) and not-engineering (1-3) rules. The +1 freshness bonus is gone
   (it sat on 135 of 165 pushes). Facebook bell snippets (<90 chars, cut "...") cap at 5
   unless `CLIENT_ASK_RE` matches. The missed `cladue` ask now gates `pass` and scores 7.
4. **No feedback loop, ever.** `feedback` polled Telegram only in the cloud pass, whose DB
   does not know the messages the home machine pushes (WhatsApp, Reddit, bell) - Telegram
   gave every reply to the cloud, which dropped it. Now the home loop (`reddit_loop.pyw`)
   runs `feedback` every minute and `leadagent.yml` skips it while the home heartbeat is
   fresh. Every lead/question push carries buttons (good / applied / seeker / promo /
   job-fulltime / not relevant), `callback_data` = verdict + url_hash prefix so a
   cloud-pushed lead resolves at home after `cloud_sync`. `eval_cases.json` untracked and
   gitignored (it stores lead text; the repo is public).
5. **Facebook: the bell is a keyhole.** `cladue` has had no bell entry since 11-26 22:31
   (Startups since 11-27); bundles fell from 118-186/day to 3-31/day. Extension 0.2.1 was
   never loaded (no `heartbeat loaded` line ever). Bare-link messages removed (counted in
   the log only). **Feed reader (0.3.0, Or approved "1 sounds good"):** a second pinned tab
   visits `config.FB_FEED_GROUPS` (12: tier A + `cladue` + `automationisrael`) newest-first,
   one group per 4-min tick, each group every 45-60 min, 07:00-23:30, never while Or's
   focused tab is Facebook; scrolls 4 screens, reads post text (cut at "See more",
   ~120-450 chars, measured) and permalinks when present; any block sign stops everything
   for 3 days. Receiver `POST feed`: a group's first visit only records what is there;
   later, unseen posts (text-hash keyed) are ingested; a feed post that expands an unpushed
   bell snippet re-runs `pipeline.process` on the full text; a bell entry the feed already
   had is skipped; 3 empty visits in a row → one Telegram line. Probed live on `cladue` and
   `1027511938680919`: logged-in feed loads, 5 scroll steps gave 16 posts. Unproven: that
   the feed keeps loading when the pinned tab is in the background (`hidden=` is logged).
**Or must reload the extension once on chrome://extensions** (0.1.0 → 0.3.0); later versions
load themselves. Receiver and home loop restarted. `test_gate.py` 94/94.

### Next session
- Confirm 0.3.0 loaded: `fb_bell.log` has `heartbeat loaded n=` and `feed visit ... posts=N`;
  check `hidden=True` visits still return posts. If not, open the reader tab in its own window.
- Count button verdicts after a week; feed `gate_*` misses into `test_gate.py`.
- `wa_notify`: check one `dumpsys notification` dump for a number in `sender_person` (needs the
  phone, no `--wa-pass` running).
- Optional: a MAIN-world script could read the full post behind "See more" from React props
  (not verifiable from the Chrome tool, which runs in an isolated world).

## 2026-12-08: why pushes fell (Or: "barely got leads… more relevant, not garbage, more channels")

**Measured.** Supply did not fall (~2,170 inserted/day, ~170 gate-passed/day). Pushes fell
6.9/day -> 2.7/day on 12-02, the day `confirm_client` went live: it capped 50 of 77 leads that
scored >=6 in the week. Read by hand, ~44 were the garbage Or complained about and ~4-6 were real
leads. So the honest flow is ~2-3 good leads a day. All 3 "good" verdicts so far are Israeli
Facebook group asks from the bell / feed reader. Only 5 verdicts exist in total.

**Done.**
- `confirm_client` overrides: a hiring title with freelance/contract/part-time is a buyer; "חסר לי
  ספק" style supplier asks are buyers; a bell snippet with a visible ask is not capped as a seller.
  `enforce_advice` now also reads the post for tool-recommendation asks. 14 new cases in `test_gate.py`.
- Gate keywords: ChatGPT / Claude / OpenAI / "chat bot" / MCP / voice agent / X bot / אוטומציות
  (plural) etc. **Measured weak**: of 9,038 offtopic rows in 7 days, 55 now pass and the sample was
  all chatter. Wider `REDDIT_SEARCH_TITLE_RE` (looking for / need / freelance / contract / $):
  on 7 subs' newest posts it added 24 kept posts, 5 passed the gate, at most 1 real. Kept because
  cheap; do not expect leads from either.
- Feed reader: 12 -> 18 groups (the ones with leads >=6 it did not visit), and a Telegram alert
  when the reader window is hidden >30 daytime minutes (it was blind ~22 h on 12-07/08).
- **New source `discourse/<label>`** (`fetchers/discourse_fetcher.py`): 8 forum job categories.
  First real pass: 9 topics in 4 days, 0 pushed (best: an n8n accounting pilot that needs
  Portuguese, scored 4). A 10-day dry run had 7 gate-passes, 3-4 of them real asks. Low volume,
  near-zero competition.
- **New job `websearch`** (Tavily API, LinkedIn posts + Facebook posts). Built, **never run**:
  no key yet. It is a trial; see the fetcher docstring for the switch-off rule.
- `leadagent.yml` uploads `leads.db.enc` too, so cloud finds come home after every pass, not only
  after an `fbnight` run (those fire 3-5x a day, not 48).
- Dead weight: aijobs off (403 since 09-02 from everywhere), Comeet Hailo removed (400),
  LinkedIn scraper only in the 23:17 / 01:17 UTC passes, boards that return nothing 8 runs in a
  row now alert, title-only Reddit cross-posts dedup (a $120-150/hr lead was pushed twice).

**Channels checked and rejected 2026-12-08 (do not re-propose):** Telegram expansion (~150 handles
probed: Russian marketing gigs or full-time feeds, 0 usable); Google Custom Search API (closed to
new users); Brave Search API (needs a card); Serper (one-off credits); public SearXNG (429/403);
Marginalia; Guru / Freelancehunt (403); Contra / Arc (JS shell); Codementor, Truelancer (404);
Workana / Useme / Kwork (captcha, bid wars); Kolabtree (science consulting, ~0 ML); drushim /
alljobs (full-time); mr.gov.il, World Bank, UNGM tenders (firm-scale); HN full-text search
(only seekers outside the monthly threads); Discourse forums with no live job category
(Hugging Face, Ultralytics, Roboflow, LangChain, OpenAI, Cursor, Streamlit, Retool, CrewAI,
Latenode, Rasa, KNIME, Camunda); Make "Offer Help" (freelancers advertising).

### Next session
- After a week: pushes/day and verdicts vs the 12-02 -> 12-08 baseline (2.7/day); Discourse yield
  per label (drop labels with 0 gate-passes); did any `confirm_client` override admit junk.
- If `TAVILY_API_KEY` was set: `websearch` leads >=6 after 7 days, else switch it off.
- `fb_bell.log`: the 6 new feed groups show "first visit" lines; any `hidden-window alert`.

## 2026-12-09 night: both keys in (Groq, Tavily), the search source goes live

- **Groq** (`GROQ_API_KEY`, in `.env` and repo secrets). `llama-3.3-70b-versatile` left the free
  plan on 2026-08-16, so the provider entry would have failed; now `openai/gpt-oss-120b` with
  `qwen/qwen3.8-27b` and `openai/gpt-oss-20b` as backups. Measured: ~2,100 tokens a lead,
  1,000 req/day and 8K tokens/min PER MODEL. The backlog step fired a call a second and every
  model 429'd after 3 leads, so providers take a `min_gap` (17 s) and the chain waits for the
  soonest one. Cloud pass after the fix: 25 backlog leads scored, 0 Groq 429s.
- **Tavily / `websearch` is ON.** Dry run of 44 queries: 56 gate survivors, ~15 real asks on
  reading. Then all cached results through the pipeline: **92 posts -> 13 pushed, 12 of them
  real client asks** (LinkedIn "AI Chatbot Developer or Solution Provider", Facebook "מחפש מפתח/ת
  AI פרקטי/ת לבניית סוכנים", "מחפשת מישהו... אוטומציות ובניית סוכנים. כמובן בתשלום", ...). The one
  miss (a sales-partner ask floored to 6) is fixed in `enforce_client_ask`. Rules that came out
  of the dry run: both kinds need DOMAIN + an intent word (the Hebrew "דרוש פרילנסר" queries
  return drivers and flats); the API returns no date and `time_range` is loose, so a LinkedIn
  post is dated from its activity id (top 41 bits = ms) and dropped after 10 days; Facebook
  posts are dated only when the snippet carries "5w ·", **otherwise their age is unknown** -
  watch for "old" verdicts. LinkedIn asks often have 10-60 comments: competition is real there.
- **The local Ollama model vanished on 12-09 ~10:38** (`~/.ollama/models` recreated empty, most
  likely an Ollama update; not this project's doing). Home scoring fell to Gemini/OpenRouter and
  145 leads sat unscored until the Groq key arrived. `ollama pull qwen2.5:7b` restored it and
  the backlog was scored. Nothing alerts on this: `scoring_watch` runs in the cloud pass only.
- **Feed reader blind again, 12-09 18:08 -> night** (hidden=True, 1 post a visit), window
  neither minimized nor covered (raising it changed nothing), Chrome had the flag. Working
  theory: a link opened as a second tab in the reader's window, leaving the reader tab in the
  background. Extension 0.3.4 re-selects its own tab before a visit and logs
  `reader_reactivated`. **Unverified** - check `fb_bell.log` after 07:00: if visits are still
  hidden without that heartbeat, the theory is wrong. 23:15: the extension reloaded itself to
  0.3.4 and visits were visible again at once (12-13 posts), but with NO `reader_reactivated`
  line - so the reload cured it and the cause is still not known. If it goes blind again, an
  extension reload is the known cure; consider reloading it automatically after N hidden visits. The hidden-window Telegram alert fired
  twice that evening, as built.
- **Held leads re-checked**: 47 caps from 6 days re-run; 2 pushed late (the "בניתי לידידה...
  ביקשה בוט AI" supplier ask and "[Hiring] Freelance AI Developer"). A daily **"Held back
  yesterday"** Telegram message (home loop, `job_held_report`, after 08:00) now lists leads
  scored 7+ then capped, so a wrong cap is visible.
- **Groq second opinion on low scores: measured, NOT built.** 353 leads in 14 days sat at 3-5
  on direct channels with an ask regex (328 of them Reddit). 45 re-scored on Groq: 39 went to
  <=2, 1 went to 7 (a paid "expert panel" ad). The 7B model's lows are right; the misses are
  not there. Do not re-propose. The day's 145-lead backlog scored on Groq gave 5 pushes.
- The home loop now also runs `scoring_watch` (alert when >30 leads of the last 24 h are unscored).
- First day of round 1: the 6 new feed groups are visited (13 visits each, first-visit recorded);
  Discourse: 9 topics, 0 pushed; no loop errors.

## Open items
- **Or's to-do (decided 2026-11-11):** sign up to **Alignerr** (one-attempt assessment: prepare)
  and **Mercor** (CV + about 20 min AI interview). The profile text is in `talent_networks.md`.
  Don't buy equipment for a project before it has actually started.
- **Check ~11-15:** replies to the agency emails, and whether Or joined Alignerr/Mercor. If agencies
  reply, queue the 24 weak fits; if none reply, rewrite the hook rather than send more.
- **WhatsApp is close to tapped out as a lead source.** If the dead-skip leaves under ~20 active
  groups yielding nothing by ~11-25, stop spending effort on joins and put it into email outreach.
- **Reddit replies still need a Reddit app** (free, `REDDIT_CLIENT_ID`/`SECRET`/`USERNAME`/
  `PASSWORD`); without them `replier.py` cannot send, and only Or can create the app.
- **Cloud WhatsApp select has no LLM.** Its pass runs at 03:48 UTC, after lead scoring has spent the
  OpenRouter free quota. Low value while the pool is tapped out (see 2026-11-04). If the pool grows
  again, rate it in the first slice after 00:00 UTC, or add a free Groq/Cerebras key (needs Or's
  sign-up; the secrets are already wired in `wanight.yml`).
- **Phone:** reconnected and Wi-Fi adb is set (2026-10-21 22:20). Still to build:
  the night crawl (Community sister-groups + group-description invite links). It needs live screens
  for resource ids.
- **F5Bot sign-up (Or, 2 min):** f5bot.com with orzilber0@gmail.com, then add the keywords above.
- ~~25 Oct 2026 clock change~~ done 2026-10-24: `wanight.yml` crons, `MODE` (`'50 3 * * *'`) and
  the chain window moved +1h UTC. The other workflows' Israel times now run an hour earlier
  (morning report 06:25 IL); shift them back in late March if that matters.
- **WhatsApp "read more" tap** once `wa_phone.py --status` shows truncated > 0.
- **Nothing is blocked on the user.** Checked 2026-09-06: the two standing "user action" items
  (join FB / WhatsApp groups) were measured and demoted below — see the yield table reasoning.
  The pipeline runs unattended.

- **⭐ User action, highest value (3 min): Gmail app password** → `IMAP_USER`/`IMAP_PASSWORD` +
  the two GitHub secrets. LinkedIn job alerts are *already* arriving daily with on-target
  $100–150/hr CV leads; the agent simply can't read them. This also unlocks every private FB group
  and Upwork/Wellfound. Nothing else on this list comes close in value per minute.
- ~~**User action:** join the 14 private FB groups~~ → **demoted 2026-09-06, measured.** Over the
  last 30 days *all* Facebook surfaces combined produced **38 leads, 1 at ≥7**, while Reddit gave
  613/16 and LinkedIn 175/5 — and LinkedIn's number was suppressed the whole time by the
  `iso-8859-8-i` crash. 14 more private groups cannot plausibly beat that, and joining is the one
  action the agent must never take on Or's behalf. The list stays in `facebook_groups.md` as
  optional upside; nobody should feel behind for ignoring it. The no-join surface
  (`facebook/search`, via the search index) already covers the same ground at the same yield.
- ~~**User action:** join the 2–3 ranked WhatsApp groups~~ → **demoted 2026-09-06**, same reason.
  Discovery-only is a design rule, not a gap: driving WhatsApp Web would put Or's personal number
  at risk. `whatsapp_groups.md` keeps the 3 live ranked invites if he ever wants them.
- The LinkedIn **saved-search alerts are already set up** — this was previously listed as a pending
  user action and was wrong. Verified 2026-08-06 in Gmail.
- 15 WhatsApp invites still `pending` (behind the per-run cap) — the daily job drains 10/day, or
  run `discover_whatsapp_groups.py --cap 25` once to clear them.
- Watch LinkedIn yield for a few days: guest filters are unreliable, so most of each run gates out
  as full-time. If yield stays ~0 while the email alerts deliver, demote the scraper to a longer
  interval (or drop it) and keep the email path.
- 17 FB groups still unprobed — now handled by the weekly **cloud** `fbgroups.yml` run
  (12/run). Never probe from the home IP: a Facebook throttle there surfaces as a
  login/checkpoint wall on Or's own account.
- 5 IL public groups unreached in the 2026-07-14 scan (listed above) — the cloud scraper's
  rotation covers them now.
- Resolve the slug for *"בינה מלאכותית בגובה העיניים | AI פרקטי"* (found in Gmail, looks like a
  genuinely relevant Hebrew AI group) and add it to the discovery table.
- Watch the LinkedIn Easy Apply pass for a few days. Expect most of it to gate out as
  `gate_full_time` — that's correct. If yield stays ~0, drop the dimension rather than loosening
  `FT_RE`; no-full-time is a hard user rule.
- Idea parked: ingest Google-indexed FB post snippets (`site:facebook.com/groups/<slug>`) for public groups the scraper can't render
- Idea parked: local Ollama scoring if the user prefers not to use Gemini
- Idea parked: Reddit subs evaluated and rejected — r/slavelabour (low pay), r/INAT (unpaid
  revshare), r/freelance (bans job posts), r/WorkOnline (non-tech microtasks), r/remotework
  (articles); r/jobbit + r/gameDevClassifieds looked low-fit but were never measured

## Daily operation
```
run.bat                      # or: python -X utf8 main.py    (scheduler loop)
python -X utf8 main.py --export-html leads.html   # refresh the lead browser
python -X utf8 discover_whatsapp_groups.py --write   # refresh the joinable-groups table
```
DB: `leads.db` (~3,950 leads). Logs: `agent.log`. 20 scheduler jobs.
