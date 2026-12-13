# AgentLead — Project Status & Session Log

*Last updated: 2026-12-13*

A zero-cost lead-generation agent that monitors freelance/contract opportunities
across the web, filters them to Or's niches (computer vision, OCR, image
processing, ML, algorithms, data visualization, AI automation, AI web/apps),
and will score + push + auto-reply once API keys are added.

---

The full session history is in `docs/session_log.md` (grep it; do not read it whole).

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
