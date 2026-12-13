# Facebook: group discovery, the bell reader, the feed reader

Moved verbatim from CLAUDE.md on 2026-12-13.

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
