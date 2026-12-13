# WhatsApp: phone joining + reading, night hunt, home rating

Moved verbatim from CLAUDE.md on 2026-12-13.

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

**WhatsApp group names are rated at home (2026-11-17).** The cloud's free LLMs mostly fail,
which left 618 names unrated and the night list empty. `wanight.yml` uploads the encrypted
`wa.db` as artifact `wadb-<run>` (2 days); `wa_night.rate_home` downloads it, rates unrated
names with local Ollama, and commits `whatsapp_rated.txt` (code + score, no lead data), which
the cloud applies with `apply_rated` (the file wins for its codes). Ollama is unreliable both
ways: the batch pass is too generous (a motorbike group scored 3), so every 2-3 gets a strict
single-name `_ollama_confirm`, which in turn drops some good Israeli AI/dev names unless a
`WA_FREELANCE/BUYER/CV_GROUP_RE` regex matches. The first batch was corrected by hand; later
batches are unaudited, so spot-check `whatsapp_top50.md` when joins look off.
