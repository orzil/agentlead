"""Lead-generation agent - free-tier-only pipeline.

Run modes:
    python main.py                  run forever (scheduler loop)
    python main.py --once           run every fetcher once, then exit
    python main.py --test-telegram  send a test message to your Telegram bot
    python main.py --score-test "some job post text"   score one text and print it
    python main.py --digest-now     send the pending digest immediately
    python main.py --stats          print DB counts per status/source
"""
from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import config
import db
import notifier
import pipeline
from fetchers import (
    aijobs_fetcher,
    braintrust_fetcher,
    companies_fetcher,
    discourse_fetcher,
    email_fetcher,
    facebook_public_fetcher,
    fbsearch_fetcher,
    hn_fetcher,
    jobboards_fetcher,
    jobicy_fetcher,
    linkedin_fetcher,
    mercor_fetcher,
    reddit_fetcher,
    remotive_fetcher,
    secrettlv_fetcher,
    telegram_fetcher,
    websearch_fetcher,
    weworkremotely_fetcher,
)

log = logging.getLogger("main")

ERROR_THROTTLE_SECONDS = 6 * 3600  # at most one Telegram error alert per job per 6h


def setup_logging() -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s [%(name)s] %(message)s")
    # bounded: the phone pass appends here every few minutes, forever
    # AGENT_LOG: a second long-running process (the home Reddit trickle) gets its
    # own file - two processes rotating one file on Windows fight over the lock
    file_h = logging.handlers.RotatingFileHandler(
        os.environ.get("AGENT_LOG") or config.LOG_PATH, maxBytes=5 * 1024 * 1024,
        backupCount=2, encoding="utf-8")
    file_h.setFormatter(fmt)
    handlers: list[logging.Handler] = [file_h]
    if sys.stdout is not None:          # pythonw has no console
        console_h = logging.StreamHandler(sys.stdout)
        console_h.setFormatter(fmt)
        handlers.append(console_h)
    logging.basicConfig(level=logging.INFO, handlers=handlers)
    logging.getLogger("httpx").setLevel(logging.WARNING)


# --- jobs --------------------------------------------------------------------

def job_reddit(conn) -> None:
    pipeline.ingest_many(conn, reddit_fetcher.fetch(), "reddit")


def job_reddit_search(conn) -> None:
    pipeline.ingest_many(conn, reddit_fetcher.fetch_search(), "reddit_search")


def job_reddit_trickle(conn) -> None:
    """One Reddit feed per tick from the home PC (see REDDIT_TRICKLE_SECONDS),
    plus a heartbeat the cloud reads to skip its own bursty Reddit jobs."""
    leads, ok = reddit_fetcher.fetch_next(conn)
    if leads:
        pipeline.ingest_many(conn, leads, "reddit")
    if ok and not os.environ.get("GITHUB_ACTIONS"):
        last = float(db.kv_get(conn, "reddit_home_beat", "0") or 0)
        if time.time() - last > 20 * 60:
            import subprocess
            r = subprocess.run(["gh", "variable", "set", "REDDIT_HOME_AT", "--repo",
                                "orzil/agentlead", "--body", str(int(time.time()))],
                               capture_output=True, text=True, timeout=60,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                db.kv_set(conn, "reddit_home_beat", str(time.time()))
            else:
                log.warning("reddit heartbeat failed: %s", (r.stderr or "")[:120])


def job_linkedin(conn) -> None:
    pipeline.ingest_many(conn, linkedin_fetcher.fetch(conn), "linkedin")


def job_whatsapp_read(conn) -> None:
    """Join + read WhatsApp groups on the DEDICATED phone (official app over
    ADB, see wa_phone.py), then ingest. Local only: a no-op wherever adb isn't
    installed - notably every GitHub runner - so it never breaks a cloud pass."""
    import wa_phone
    if not os.path.exists(wa_phone.ADB):
        return
    leads = wa_phone.run_pass(conn)
    if leads:
        pipeline.ingest_many(conn, leads, "whatsapp_phone")
    if wa_phone.LAST_ERRORS:     # ingest first, then let run_job_safe alert
        raise wa_phone.PhoneError("; ".join(wa_phone.LAST_ERRORS))


def job_outbound_local(conn) -> None:
    """The local DB's own prospects: full-time CV cards read off the WhatsApp
    phone, plus the agency list (gitignored, so the cloud never sees it).
    Funding news stays a cloud job so the same company isn't pitched twice."""
    import outbound
    outbound.drip_agencies(conn)
    outbound.run(conn)


def job_whatsapp(conn) -> None:
    """Daily: harvest WhatsApp invite links out of already-stored posts and
    validate them. Discovery only - these are groups for the user to JOIN by
    hand, never automated. Network *search* stays manual (--search)."""
    import discover_whatsapp_groups as wa

    found = wa.mine_db(conn)
    checked = wa.validate_pending(conn, cap=10)
    wa.rescore(conn)
    wa.notify_new(conn)
    log.info("whatsapp: %d new invite(s) mined, %d validated", found, len(checked))


def job_hn(conn) -> None:
    pipeline.ingest_many(conn, hn_fetcher.fetch(), "hn")


def job_email(conn) -> None:
    pipeline.ingest_many(conn, email_fetcher.fetch(conn), "email")


def job_email_fb(conn) -> None:
    """Home loop only: Facebook group-post mails every 5 min. The cloud reads
    mail 7x/day (gaps up to 6h), far too slow for a group post; it skips
    Facebook mail while the home heartbeat is fresh (leadagent.yml)."""
    import imaplib
    try:
        leads = email_fetcher.fetch(conn, only={"facebook"})
    except (imaplib.IMAP4.abort, OSError) as e:
        # Gmail drops a connection now and then; the next pass is 5 min away,
        # so this is not worth a Telegram alert (it sent one on 2026-11-17)
        logging.getLogger("email").warning("email_fb: connection dropped (%s), next pass retries",
                                           str(e)[:80])
        return
    pipeline.ingest_many(conn, leads, "email")


def job_wa_rate(conn) -> None:
    """Home loop only: rate the cloud WhatsApp pool's unrated group names with
    Ollama (wa_night.rate_home). In a thread: a big batch takes minutes and the
    Reddit trickle must keep its one-feed-a-minute pace."""
    import threading
    import wa_night
    threading.Thread(target=wa_night.rate_home, daemon=True, name="wa_rate").start()


def job_facebook(conn) -> None:
    pipeline.ingest_many(conn, facebook_public_fetcher.fetch(conn), "facebook")


def job_fbsearch(conn) -> None:
    """Facebook group posts via the search index. Replaces the logged-out
    scraper, which is dead from every datacenter IP (measured: all surfaces
    redirect to login, 0 leads across three cloud runs). Touches no Facebook
    URL, so it carries no ban risk and no rate limit of its own."""
    pipeline.ingest_many(conn, fbsearch_fetcher.fetch(conn), "fbsearch")


def job_secrettlv(conn) -> None:
    pipeline.ingest_many(conn, secrettlv_fetcher.fetch(), "secrettlv")


def job_remotive(conn) -> None:
    pipeline.ingest_many(conn, remotive_fetcher.fetch(), "remotive")


def job_weworkremotely(conn) -> None:
    pipeline.ingest_many(conn, _watched(conn, "weworkremotely", weworkremotely_fetcher.fetch()),
                         "weworkremotely")


def job_jobboards(conn) -> None:
    pipeline.ingest_many(conn, _watched(conn, "jobboards", jobboards_fetcher.fetch()),
                         "jobboards")


def job_jobicy(conn) -> None:
    pipeline.ingest_many(conn, _watched(conn, "jobicy", jobicy_fetcher.fetch()), "jobicy")


def job_websearch(conn) -> None:
    """LinkedIn posts + Facebook group posts through the Tavily search API.
    No-op without TAVILY_API_KEY."""
    pipeline.ingest_many(conn, websearch_fetcher.fetch(conn), "websearch")


def job_discourse(conn) -> None:
    pipeline.ingest_many(conn, discourse_fetcher.fetch(conn), "discourse")


def job_mercor(conn) -> None:
    pipeline.ingest_many(conn, mercor_fetcher.fetch(), "mercor")


EMPTY_RUNS_ALERT = 8


def _watched(conn, name: str, leads: list) -> list:
    """These fetchers catch their own errors and return [], so a dead source is
    silent: aijobs answered 403 from 2026-09-02 and nobody was told for three
    months. A board always lists something, so EMPTY_RUNS_ALERT empty runs in a
    row raise, and run_job_safe sends its one throttled alert."""
    key = f"empty_runs_{name}"
    if leads:
        if db.kv_get(conn, key, "0") != "0":
            db.kv_set(conn, key, "0")
        return leads
    n = int(db.kv_get(conn, key, "0") or 0) + 1
    db.kv_set(conn, key, str(n))
    if n % EMPTY_RUNS_ALERT == 0:
        raise RuntimeError(f"{name} returned nothing {n} runs in a row - source dead or blocked?")
    return leads


def job_braintrust(conn) -> None:
    pipeline.ingest_many(conn, _watched(conn, "braintrust", braintrust_fetcher.fetch()),
                         "braintrust")


def job_aijobs(conn) -> None:
    pipeline.ingest_many(conn, aijobs_fetcher.fetch(), "aijobs")


def job_companies(conn) -> None:
    pipeline.ingest_many(conn, _watched(conn, "companies", companies_fetcher.fetch()),
                         "companies")


def job_telegram(conn) -> None:
    pipeline.ingest_many(conn, telegram_fetcher.fetch(conn), "telegram")


def job_feedback(conn) -> None:
    """Read Or's one-word Telegram replies and act on them. This is the only
    channel through which his judgement reaches the code permanently."""
    import feedback
    feedback.poll(conn)


def job_cloud_sync(conn) -> None:
    """Pull leads the CLOUD found into the local DB, then score them.

    The cloud keeps leads.db in the Actions cache - a different database from
    this one - and it cannot score (no Ollama on runners, Gemini's free tier
    dies after ~20 calls). Without this job those leads pile up unseen: 1,560
    were stranded before it existed. Runs locally only; no-ops without gh.
    """
    import sync_cloud

    stats = sync_cloud.run_once()
    if stats and stats.get("leads_added"):
        log.info("cloud sync: %s", stats)


def job_linkcheck(conn) -> None:
    """Verify the leads the user is about to act on are still live. Age alone is
    a poor proxy: boards pull postings early and community threads stay open
    for months."""
    import linkcheck
    linkcheck.verify(conn, limit=40, min_score=config.DIGEST_THRESHOLD)


def job_outbound(conn) -> None:
    """Daily batch of agency / funding-news prospects in Or's niche, with a contract pitch."""
    import outbound
    import outbound_news
    outbound_news.run(conn)      # funding/launch news -> prospects (free RSS)
    outbound.run(conn)


def job_digest(conn) -> None:
    """Send the daily digest of borderline (6-7) leads once per day after DIGEST_HOUR."""
    today = datetime.now().strftime("%Y-%m-%d")
    if datetime.now().hour < config.DIGEST_HOUR:
        return
    if db.kv_get(conn, "last_digest_date") == today:
        return
    rows = db.digest_pending(conn)
    if rows:
        if notifier.send_digest(rows):
            for r in rows:
                db.set_status(conn, r["id"], "digested")
    db.kv_set(conn, "last_digest_date", today)
    log.info("digest: sent %d leads", len(rows))


HELD_REPORT_HOUR = 8        # local time on the home PC
HELD_REPORT_MAX = 8


def held_report_text(conn, hours: int = 24) -> str | None:
    """Leads the author check (scorer.confirm_client) capped from >=7 in the last
    `hours`, newest first. A wrong cap is invisible otherwise: its first week it
    held ~5 real leads among 50 and nobody could have known (2026-12-08)."""
    import html
    import re
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    rows = conn.execute(
        "SELECT source, url, raw_text, reasoning FROM leads WHERE fetched_at >= ? "
        "AND reasoning LIKE '[author=%' ORDER BY id DESC", (cutoff,)).fetchall()
    lines = []
    for r in rows:
        m = re.match(r"\[author=(\w+), engineering=(\w+): was (\d+)/10", r["reasoning"] or "")
        if not m or int(m.group(3)) < 7:
            continue
        first = " ".join((r["raw_text"] or "").split())[:90]
        url = r["url"] if r["url"].startswith("http") else ""
        link = f' <a href="{html.escape(url, quote=True)}">open</a>' if url else ""
        lines.append(f"• <b>{m.group(3)}→held</b> ({m.group(1)}) "
                     f"{html.escape(r['source'][:28])}: {html.escape(first)}{link}")
    if not lines:
        return None
    more = f"\n…and {len(lines) - HELD_REPORT_MAX} more" if len(lines) > HELD_REPORT_MAX else ""
    return ("\U0001F50E <b>Held back yesterday</b> (scored 7+, then judged not a client). "
            "Skim for a real one:\n" + "\n".join(lines[:HELD_REPORT_MAX]) + more)


def job_held_report(conn) -> None:
    """Home loop only (the home DB is the one that scores Reddit and Facebook):
    once a day after HELD_REPORT_HOUR, one Telegram message."""
    today = datetime.now().strftime("%Y-%m-%d")
    if datetime.now().hour < HELD_REPORT_HOUR or db.kv_get(conn, "held_report_date") == today:
        return
    text = held_report_text(conn)
    if text:
        notifier._send_raw(text)
    db.kv_set(conn, "held_report_date", today)
    log.info("held report: %s", "sent" if text else "nothing held")


def job_scorecard(conn) -> None:
    """Sunday (Israel) Telegram: what each source produced this week and what
    Or's outreach got back - so dead sources get cut on numbers, not hunches.
    Runs in the cloud (its sources) and on the phone PC (WhatsApp + agencies)."""
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo("Asia/Jerusalem"))
    week_id = now.strftime("%G-W%V")
    if now.weekday() != 6 or now.hour < 9 or db.kv_get(conn, "scorecard_week", "") == week_id:
        return
    since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    rows = conn.execute(
        "SELECT CASE WHEN instr(source,'/') THEN substr(source,1,instr(source,'/')-1) "
        "ELSE source END root, COUNT(*) n, SUM(score >= 6) good, "
        "SUM(notified_at IS NOT NULL) pushed FROM leads WHERE fetched_at >= ? "
        "GROUP BY root ORDER BY pushed DESC, good DESC, n DESC", (since,)).fetchall()
    where = "cloud" if os.environ.get("GITHUB_ACTIONS") else "phone PC"
    lines = [f"\U0001F4CA <b>Weekly scorecard ({where})</b> - source: posts / ≥6 / pushed"]
    lines += [f"{r['root']}: {r['n']} / {r['good'] or 0} / {r['pushed'] or 0}" for r in rows[:14]]
    verdicts = conn.execute("SELECT verdict, COUNT(*) FROM leads WHERE verdict_at >= ? "
                            "GROUP BY verdict", (since,)).fetchall()
    if verdicts:
        lines.append("your verdicts: " + ", ".join(f"{v[0]} {v[1]}" for v in verdicts))
    pros = conn.execute("SELECT status, COUNT(*) FROM prospects GROUP BY status").fetchall()
    if pros:
        lines.append("outreach: " + ", ".join(f"{p[0]} {p[1]}" for p in pros))
    notifier._send_raw("\n".join(lines))
    db.kv_set(conn, "scorecard_week", week_id)


# Cloud scoring died silently for days (2026-10: provider 404 + Gemini quota) and
# an unscored lead is never pushed. Fresh unscored leads piling up is the symptom.
STUCK_SCORING_MIN = int(os.environ.get("STUCK_SCORING_MIN", "30"))


def job_scoring_watch(conn) -> None:
    day = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    n = conn.execute("SELECT COUNT(*) FROM leads WHERE status='scored' AND score IS NULL AND fetched_at >= ?",
                     (day,)).fetchone()[0]
    if n > STUCK_SCORING_MIN:
        raise RuntimeError(f"{n} leads from the last 24h are unscored - the LLM "
                           "providers are failing, nothing is being pushed")


JOBS = [
    # (name, interval seconds, function)
    ("email", 5 * 60, job_email),           # Facebook / Upwork / Wellfound / LinkedIn alerts
    ("hn", 60 * 60, job_hn),
    # forum job categories (Make, n8n, OpenCV, ...): direct client asks, ~20 s a
    # run. Also in the home loop; the cloud skips it while the home heartbeat is fresh
    ("discourse", 20 * 60, job_discourse),
    ("websearch", 3 * 3600, job_websearch),    # search API, 4 queries a run; no-op without a key
    ("secrettlv", 2 * 3600, job_secrettlv),
    ("braintrust", 2 * 3600, job_braintrust),  # 100%-freelance marketplace
    # aijobs: off since 2026-12-08. aijobs.net has answered 403 to every request
    # since 2026-09-02, from the cloud and from home, plain and browser headers.
    # ("aijobs", 2 * 3600, job_aijobs),
    ("companies", 6 * 3600, job_companies),    # curated AI/CV company boards
    ("telegram", 45 * 60, job_telegram),       # public channel previews
    ("weworkremotely", 2 * 3600, job_weworkremotely),
    ("jobboards", 3 * 3600, job_jobboards),    # arbeitnow + workingnomads + jobspresso
    ("jobicy", 4 * 3600, job_jobicy),          # remote AI/ML/data, has freelance/part-time flag
    ("mercor", 2 * 3600, job_mercor),          # AI-training expert gigs, hourly; one JSON call
    ("remotive", 8 * 3600, job_remotive),      # rate-limited ~4/day, 24h-delayed
    ("fbsearch", 45 * 60, job_fbsearch),    # post permalinks from the search index
    ("facebook", 8 * 3600, job_facebook),      # public groups; self-caps at 3 runs/day
    ("whatsapp_read", 2 * 3600, job_whatsapp_read),  # dedicated phone over ADB (local; no-op without adb)
    ("whatsapp", 24 * 3600, job_whatsapp),     # mine invite links out of stored posts
    # The slow three go after every cheap source. On a GitHub IP they cost
    # ~2.5 + 17 + 9 min (measured 2026-10-23), and the ~17 cheap jobs used to
    # wait behind them - so those sources' pushes landed ~26 min late every run.
    ("linkedin", 90 * 60, job_linkedin),    # guest endpoint; self-cools 6h on a bot-wall
    ("reddit", 10 * 60, job_reddit),         # 13 subs x 8s spacing ~= 2 min/run (local)
    ("reddit_search", 20 * 60, job_reddit_search),  # sitewide search, t=week window
    ("feedback", 60, job_feedback),            # verdict buttons / one-word replies
    ("cloud_sync", 20 * 60, job_cloud_sync),   # pull cloud-found leads home
    ("linkcheck", 6 * 3600, job_linkcheck),   # drop leads whose posting died
    ("outbound", 3 * 3600, job_outbound),    # one prospect batch/day (self-limits to 20h)
    ("digest", 10 * 60, job_digest),
    ("scoring_watch", 3 * 3600, job_scoring_watch),
    ("scorecard", 3 * 3600, job_scorecard),     # Sunday: per-source + outreach numbers
]


def run_job_safe(conn, name: str, fn) -> None:
    try:
        fn(conn)
    except Exception as e:
        log.exception("job %s failed: %s", name, e)
        # self-report to Telegram, throttled. Guarded: on 2026-11-06 a "database
        # is locked" job error hit the same lock here, escaped, and killed the
        # home Reddit loop for 2 days.
        try:
            conn.rollback()
            key = f"last_error_alert_{name}"
            last = float(db.kv_get(conn, key, "0") or 0)
            if time.time() - last > ERROR_THROTTLE_SECONDS:
                notifier.send_error(name, str(e))
                db.kv_set(conn, key, str(time.time()))
        except Exception as e2:
            log.error("error alert for %s failed too: %s", name, e2)


def run_forever(only: str | None = None, skip: str | None = None) -> None:
    """The poll loop. `only`/`skip` pick jobs, e.g. the home Reddit trickle:
    main.py --loop --only reddit_trickle,cloud_sync (reddit_trickle is a
    loop-only job: never part of a --once pass or the default loop)."""
    conn = db.connect()
    wanted = {s.strip() for s in only.split(",")} if only else None
    unwanted = {s.strip() for s in skip.split(",")} if skip else set()
    import agency_mail
    # loop-only jobs: never in a --once pass or the default loop (home PC only)
    loop_only = [("reddit_trickle", config.REDDIT_TRICKLE_SECONDS, job_reddit_trickle),
                 ("agency_mail", 10 * 60, agency_mail.job),
                 ("email_fb", 5 * 60, job_email_fb),
                 ("wa_rate", 6 * 3600, job_wa_rate),
                 ("held_report", 15 * 60, job_held_report)]
    pool = JOBS + loop_only
    jobs = [j for j in pool if (j[0] in wanted if wanted else j not in loop_only)
            and j[0] not in unwanted]
    next_run = {name: 0.0 for name, _, _ in jobs}
    log.info("lead-agent started (backend=%s, telegram=%s, jobs=%s)",
             config.LLM_BACKEND,
             "on" if config.TELEGRAM_BOT_TOKEN else "OFF -> outbox.log",
             ",".join(n for n, _, _ in jobs))
    while True:
        now = time.time()
        for name, interval, fn in jobs:
            if now >= next_run[name]:
                run_job_safe(conn, name, fn)
                next_run[name] = time.time() + interval
        time.sleep(15 if wanted and "reddit_trickle" in wanted else 30)


def run_once(only: str | None = None, skip: str | None = None) -> None:
    """Single pass over the fetchers.

    `only`/`skip` exist because a full pass does not fit in one cloud run:
    `reddit` alone burns ~17 min on a GitHub IP (Reddit 429s nearly every sub,
    so the 20s/40s backoff fires 13 times), which starved every source after
    `linkedin` - they were never reached before the timeout. Splitting the pass
    across two workflows is what gets the other ~13 sources fetched at all.
    """
    wanted = {s.strip() for s in only.split(",")} if only else None
    unwanted = {s.strip() for s in skip.split(",")} if skip else set()
    if wanted:
        known = {name for name, _, _ in JOBS}
        for bad in wanted - known:
            log.warning("--only: no such job %r (known: %s)", bad, sorted(known))
    conn = db.connect()
    ran = 0
    for name, _, fn in JOBS:
        if name == "digest":
            continue
        if wanted is not None and name not in wanted:
            continue
        if name in unwanted:
            continue
        log.info("--- running %s ---", name)
        run_job_safe(conn, name, fn)
        ran += 1
    log.info("--once complete: %d jobs run", ran)
    print_stats(conn)


def score_backlog(conn, limit: int) -> None:
    """Score stored-unscored leads (run this right after adding a Gemini key).

    Newest first. Telegram pushes fire only for score>=PUSH leads fetched in
    the last 5 days - older gigs are likely filled, so they go to the DB/exports
    without pinging your phone.
    """
    import json as _json
    from datetime import datetime, timedelta, timezone

    import scorer
    from models import Lead

    rows = conn.execute(
        "SELECT * FROM leads WHERE status='scored' AND score IS NULL "
        "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    if not rows:
        print("backlog empty - nothing to score")
        return
    print(f"scoring {len(rows)} leads (Gemini free tier, ~6.5s per lead; "
          f"ETA ~{len(rows) * 7 // 60} min). Ctrl+C safe - progress is saved per lead.")
    fresh_cutoff = datetime.now(timezone.utc) - timedelta(days=5)
    counts: dict[str, int] = {}
    for i, row in enumerate(rows, 1):
        lead = Lead(source=row["source"], url=row["url"], raw_text=row["raw_text"],
                    author=row["author"])
        try:
            score = scorer.score_lead(lead)
        except Exception as e:
            log.error("backlog scoring failed for %s: %s", row["id"], e)
            continue
        if score is None:
            print("no LLM backend configured - set GEMINI_API_KEY first")
            return
        import freshness
        score, _ = freshness.apply(score, row["posted_at"], row["raw_text"],
                                   row["fetched_at"])
        fetched = None
        try:
            fetched = datetime.fromisoformat(row["fetched_at"])
        except (TypeError, ValueError):
            pass
        is_fresh = fetched is not None and fetched >= fresh_cutoff
        if score.score >= config.PUSH_THRESHOLD:
            db.save_score(conn, row["id"], score, "scored")
            if is_fresh:
                pitch = scorer.draft_pitch(lead) if config.PITCH_DRAFTS else None
                fresh_row = conn.execute("SELECT * FROM leads WHERE id=?", (row["id"],)).fetchone()
                if notifier.notify_lead(fresh_row, pitch=pitch):
                    db.set_status(conn, row["id"], "notified")
            bucket = "pushed" if is_fresh else "high_not_pushed"
        elif score.score >= config.DIGEST_THRESHOLD:
            db.save_score(conn, row["id"], score, "digest_pending")
            bucket = "digest_pending"
        else:
            db.save_score(conn, row["id"], score, "scored")
            bucket = "low"
        counts[bucket] = counts.get(bucket, 0) + 1
        if i % 25 == 0:
            print(f"  {i}/{len(rows)} done {counts}")
    print(f"backlog scored: {counts}")
    print("now run:  python main.py --export-html leads.html   (or --export-csv --min-score 7)")


def regate(conn) -> None:
    """One-time cleanup: re-run the (stricter) classifier over existing unscored
    candidates and re-bucket them. Safe to run repeatedly."""
    import prefilter
    from models import Lead

    # Also reconsider gated_out rows: widening the keyword gate (e.g. adding YOLO
    # and OpenCV in 2026-08) only helps future posts unless what it already
    # rejected gets a second look. Rows killed for reasons that cannot change
    # (stale, closed) are skipped - re-running those wastes an LLM call each.
    rows = conn.execute(
        "SELECT id, source, url, raw_text, posted_at FROM leads "
        "WHERE (status='scored' AND score IS NULL) OR status='partnership' "
        "   OR (status='gated_out' AND COALESCE(reasoning,'') NOT LIKE '%stale%' "
        "       AND COALESCE(reasoning,'') NOT LIKE '%closed%')"
    ).fetchall()
    counts: dict[str, int] = {}
    for r in rows:
        posted = None
        try:
            posted = datetime.fromisoformat(r["posted_at"]) if r["posted_at"] else None
        except (TypeError, ValueError):
            pass
        lead = Lead(source=r["source"], url=r["url"], raw_text=r["raw_text"],
                    posted_at=posted)   # the staleness gate needs this
        verdict = prefilter.classify(lead)
        counts[verdict] = counts.get(verdict, 0) + 1
        if verdict == "pass":
            if r["id"]:  # ensure it's back in the candidate pool
                conn.execute("UPDATE leads SET status='scored', reasoning=NULL WHERE id=?",
                             (r["id"],))
        elif verdict == "partnership":
            conn.execute("UPDATE leads SET status='partnership', "
                         "reasoning='gate: partnership' WHERE id=?", (r["id"],))
        elif verdict == "question":
            conn.execute("UPDATE leads SET status='question', "
                         "reasoning='gate: question' WHERE id=?", (r["id"],))
        else:
            conn.execute("UPDATE leads SET status='gated_out', reasoning=? WHERE id=?",
                         (f"gate: {verdict.removeprefix('gate_')}", r["id"]))
    conn.commit()
    print(f"re-classified {len(rows)} candidates:")
    for k in sorted(counts, key=counts.get, reverse=True):
        print(f"  {k:18} {counts[k]}")


def print_replies(conn) -> None:
    for status in ("pending", "failed", "sent"):
        rows = db.replies_by_status(conn, status)
        if not rows:
            continue
        print(f"\n=== {status} replies ({len(rows)}) ===")
        for r in rows:
            print(f"[{r['id']}] lead {r['lead_id']} ({r['source']}, score {r['score']})")
            print(f"    {(r['message'] or '')[:200]}")
            if r["error"]:
                print(f"    ERROR: {r['error']}")
            print(f"    {r['url']}")


def approve_replies(conn, which: str) -> None:
    import replier
    if which.strip().lower() == "all":
        rows = db.replies_by_status(conn, "pending")
        ids = [r["id"] for r in rows]
    else:
        ids = [int(x) for x in which.replace(",", " ").split()]
    if not ids:
        print("no pending replies")
        return
    for rid in ids:
        db.set_reply_status(conn, rid, "approved")
        ok, err = replier.send_reply(conn, rid)
        print(f"reply {rid}: {'SENT' if ok else 'FAILED - ' + err}")


def reply_test(conn, lead_id: int) -> None:
    """Draft (but don't queue/send) a reply for one lead - dry run."""
    import replier
    row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    if not row:
        print(f"lead {lead_id} not found")
        return
    ch = replier.channel_for(row["source"])
    print(f"lead {lead_id} | source {row['source']} | channel: {ch or 'UNSUPPORTED'}")
    d = replier.draft(row)
    if d is None:
        print("no LLM backend configured (set GEMINI_API_KEY)")
        return
    print(f"should_reply: {d.get('should_reply')} | reason: {d.get('reason')}")
    if d.get("message"):
        print(f"--- draft ---\n{d['message']}")


def export_csv(conn, path: str, min_score: int, include_partnerships: bool = False) -> int:
    """Write leads to a UTF-8-BOM CSV (BOM so Excel renders Hebrew correctly)."""
    import csv

    cols = ["id", "score", "source", "category", "work_type", "summary",
            "budget", "red_flags", "status", "posted_at", "fetched_at",
            "url", "author", "lang", "raw_text"]
    excluded = "('handled', 'partnership')" if not include_partnerships else "('handled')"
    if min_score > 0:
        rows = conn.execute(
            f"SELECT * FROM leads WHERE score >= ? AND status NOT IN {excluded} "
            "ORDER BY score DESC, id DESC", (min_score,),
        ).fetchall()
    else:
        rows = conn.execute(
            f"SELECT * FROM leads WHERE status NOT IN {excluded} ORDER BY id DESC"
        ).fetchall()

    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] if c in r.keys() else "" for c in cols])
    return len(rows)


def export_html(conn, path: str, min_score: int, include_partnerships: bool = False) -> int:
    """Write a self-contained, filterable HTML dashboard of the leads."""
    import html as h
    import json as j

    excluded = "('gated_out', 'handled', 'partnership')" if not include_partnerships \
        else "('gated_out', 'handled')"
    if min_score > 0:
        rows = conn.execute(
            f"SELECT * FROM leads WHERE score >= ? AND status NOT IN {excluded} "
            "ORDER BY score DESC, id DESC", (min_score,)).fetchall()
    else:
        rows = conn.execute(
            f"SELECT * FROM leads WHERE status NOT IN {excluded} "
            "ORDER BY score IS NULL, score DESC, id DESC").fetchall()

    data = [{
        "id": r["id"], "score": r["score"], "source": r["source"],
        "category": r["category"] or "", "work_type": r["work_type"] or "",
        "summary": r["summary"] or "", "budget": r["budget"] or "",
        "url": r["url"], "posted": (r["posted_at"] or "")[:10],
        "text": (r["raw_text"] or "")[:600],
    } for r in rows]

    page = """<!DOCTYPE html><html dir="auto"><head><meta charset="utf-8">
<title>AgentLead - leads</title><style>
body{font-family:Segoe UI,Arial,sans-serif;margin:16px;background:#fafafa}
h1{font-size:20px} .bar{margin:10px 0}
input,select,button{padding:6px;font-size:14px;margin-right:8px}
table{border-collapse:collapse;width:100%;background:#fff}
th,td{border:1px solid #ddd;padding:8px;text-align:start;vertical-align:top;font-size:13px}
th{background:#2d3748;color:#fff;position:sticky;top:0}
tr:nth-child(even){background:#f4f6f8}
.s9,.s10{background:#c6f6d5!important}.s8{background:#e6ffed!important}
tr.done td{opacity:.45}
.badge{display:inline-block;padding:1px 7px;border-radius:9px;background:#2b6cb0;color:#fff;font-weight:700}
.txt{color:#555;max-width:600px}.src{white-space:nowrap}
.note{width:150px;font-size:12px;padding:3px}
a{color:#2b6cb0}</style></head><body>
<h1>AgentLead - lead browser & outreach tracker</h1>
<div class="bar">
 <input id="q" placeholder="filter text..." size="32">
 <select id="minscore"><option value="">any score</option>
  <option>6</option><option>7</option><option>8</option><option>9</option></select>
 <select id="src"><option value="">all sources</option></select>
 <select id="ct"><option value="">all</option><option value="todo">not contacted</option>
  <option value="done">contacted</option></select>
 <span id="count"></span></div>
<p style="color:#777;font-size:12px">✔ = contacted (saved in this browser via localStorage, survives re-exports). Notes save as you type.</p>
<table id="t"><thead><tr><th>✔</th><th>score</th><th>source</th><th>category</th><th>type</th>
<th>summary / text</th><th>budget</th><th>posted</th><th>link</th><th>my note</th></tr></thead>
<tbody></tbody></table>
<script>
const DATA = __DATA__;
const LS_KEY='agentlead_outreach';
let state={};try{state=JSON.parse(localStorage.getItem(LS_KEY)||'{}')}catch(e){}
function save(){localStorage.setItem(LS_KEY,JSON.stringify(state))}
const tb = document.querySelector('#t tbody');
const srcSel = document.getElementById('src');
[...new Set(DATA.map(d=>d.source.split('/')[0]))].sort().forEach(s=>{
  const o=document.createElement('option');o.textContent=s;srcSel.appendChild(o);});
function esc(x){const d=document.createElement('div');d.textContent=x||'';return d.innerHTML}
function render(){
  const q=document.getElementById('q').value.toLowerCase();
  const ms=document.getElementById('minscore').value;
  const src=srcSel.value;
  const ct=document.getElementById('ct').value;
  let n=0; tb.innerHTML='';
  for(const d of DATA){
    const st=state[d.id]||{};
    if(q && !(d.text+' '+d.summary+' '+d.source).toLowerCase().includes(q))continue;
    if(ms && (d.score==null || d.score < +ms))continue;
    if(src && d.source.split('/')[0]!==src)continue;
    if(ct==='todo' && st.done)continue;
    if(ct==='done' && !st.done)continue;
    n++;
    const tr=document.createElement('tr');
    tr.className=(d.score>=8?'s'+d.score+' ':'')+(st.done?'done':'');
    tr.innerHTML=`<td><input type=checkbox data-id="${d.id}" ${st.done?'checked':''}></td>
<td>${d.score!=null?'<span class=badge>'+d.score+'</span>':''}</td>
<td class=src>${esc(d.source)}</td><td>${esc(d.category)}</td><td>${esc(d.work_type)}</td>
<td class=txt dir=auto><b>${esc(d.summary)}</b>${d.summary?'<br>':''}${esc(d.text)}</td>
<td>${esc(d.budget)}</td><td>${esc(d.posted)}</td>
<td><a href="${d.url}" target=_blank>open</a></td>
<td><input class=note data-id="${d.id}" value="${esc(st.note||'')}" placeholder="..."></td>`;
    tb.appendChild(tr);
  }
  document.getElementById('count').textContent = n+' / '+DATA.length+' leads';
}
tb.addEventListener('change',e=>{
  const id=e.target.dataset.id; if(!id)return;
  state[id]=state[id]||{};
  if(e.target.type==='checkbox'){state[id].done=e.target.checked;save();render();}
});
tb.addEventListener('input',e=>{
  if(!e.target.classList.contains('note'))return;
  const id=e.target.dataset.id; state[id]=state[id]||{}; state[id].note=e.target.value; save();
});
['q','minscore','src','ct'].forEach(id=>document.getElementById(id).addEventListener('input',render));
render();
</script></body></html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(page.replace("__DATA__", j.dumps(data, ensure_ascii=False)))
    return len(rows)


def morning_report(conn, path: str, hours: int, min_score: int,
                   notify: bool = False) -> int:
    """Write a markdown table of everything found during the night.

    Generated in the CLOUD, because the cloud's leads.db is the one that saw the
    night (the local DB only catches up when cloud_sync runs). Committed to the
    repo so the table survives the runner and is readable in the morning without
    anything of Or's needing to be switched on.

    Unscored leads are listed in the file (sorted last) but never sent to
    Telegram: the gate alone passes too much noise.
    """
    from datetime import datetime, timedelta, timezone

    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    rows = conn.execute(
        "SELECT * FROM leads WHERE fetched_at >= ? "
        "  AND status NOT IN ('gated_out', 'handled', 'partnership') "
        "  AND (score IS NULL OR score >= ?) "
        "ORDER BY score IS NULL, score DESC, id DESC",
        (cutoff, min_score),
    ).fetchall()
    # An unscored lead never had the LLM look at it, so the gate is its only
    # check - re-run today's gate: a rule added after it was fetched (e.g. the
    # full-time field rule, 2026-11-13) must keep it off Or's phone too.
    import prefilter
    from models import Lead

    def _still_passes(r) -> bool:
        if r["score"] is not None:
            return True
        try:
            posted = datetime.fromisoformat(r["posted_at"]) if r["posted_at"] else None
        except (TypeError, ValueError):
            posted = None
        return prefilter.classify(Lead(source=r["source"], url=r["url"],
                                       raw_text=r["raw_text"] or "",
                                       posted_at=posted)) in ("pass", "question")

    rows = [r for r in rows if _still_passes(r)]

    def cell(text: str, limit: int) -> str:
        """Markdown table cells cannot contain a newline or a bare pipe."""
        t = " ".join((text or "").split())
        if len(t) > limit:
            # plain "..." not the ellipsis glyph: this string reaches the Windows
            # console via print_stats-style paths, which cp1255 cannot encode.
            t = t[: limit - 3].rstrip() + "..."
        return t.replace("|", "/")

    now = datetime.now(timezone.utc)
    lines = [
        f"# Morning report - {now.strftime('%Y-%m-%d')}",
        "",
        f"*Leads found in the last {hours}h (since "
        f"{cutoff[:16].replace('T', ' ')} UTC), score >= {min_score}.*",
        "",
    ]

    if not rows:
        lines += ["**Nothing new cleared the gate overnight.**", ""]
    else:
        by_source: dict[str, int] = {}
        for r in rows:
            root = (r["source"] or "?").split("/")[0]
            by_source[root] = by_source.get(root, 0) + 1
        top = ", ".join(f"{k} {v}" for k, v in
                        sorted(by_source.items(), key=lambda kv: -kv[1])[:8])
        strong = sum(1 for r in rows if (r["score"] or 0) >= config.PUSH_THRESHOLD)
        unscored = sum(1 for r in rows if r["score"] is None)
        tail = f", {unscored} still unscored" if unscored else ""
        lines += [
            f"**{len(rows)} leads** - {strong} at push level "
            f"(>= {config.PUSH_THRESHOLD}){tail}. Sources: {top}.",
            "",
            "| # | Score | Source | What it is | Budget | Type | Posted | Link |",
            "|---|------:|--------|------------|--------|------|--------|------|",
        ]
        for i, r in enumerate(rows, 1):
            score = r["score"] if r["score"] is not None else "-"
            lines.append(
                f"| {i} | {score} | {cell(r['source'], 22)} "
                f"| {cell(r['summary'] or r['raw_text'], 110)} "
                f"| {cell(r['budget'] or '', 20)} "
                f"| {cell(r['work_type'] or '', 14)} "
                f"| {(r['posted_at'] or '')[:10]} "
                f"| [open]({r['url']}) |"
            )
        lines.append("")

        flagged = [r for r in rows if r["red_flags"]]
        if flagged:
            lines += ["## Red flags", ""]
            for r in flagged[:15]:
                lines.append(f"- **#{r['id']}** {cell(r['red_flags'], 160)}")
            lines.append("")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # Telegram gets LLM-scored leads only. The gate is recall-first (on a job
    # channel the word "AI" is enough), so an unscored lead is mostly noise -
    # e.g. an NVIDIA recruiter job in Munich, 2026-11-13. They stay in the
    # markdown file and get scored by the next backlog pass.
    sent = [r for r in rows if r["score"] is not None]
    held = len(rows) - len(sent)
    if notify and (sent or held):
        import html as _h

        blocks = [f"\U0001F305 <b>Morning report</b> - {len(sent)} scored leads overnight"
                  + (f" ({held} more waiting for the LLM)" if held else "")]
        for r in sent:
            score = r["score"] if r["score"] is not None else "?"
            blocks.append(
                f"<b>[{score}]</b> {_h.escape(r['source'] or '')}\n"
                f"{_h.escape(cell(r['summary'] or r['raw_text'], 140))}\n"
                f"{_h.escape(r['url'] or '')}"
            )
        # _send_raw hard-truncates at 4000 chars, so pack blocks into several
        # messages under that limit rather than dropping the tail silently -
        # every lead goes out, score-ordered, split across as many Telegram
        # messages as it takes.
        chunk = ""
        for b in blocks:
            if len(chunk) + len(b) + 2 > 3500 and chunk:
                notifier._send_raw(chunk)
                chunk = ""
            chunk += ("\n\n" if chunk else "") + b
        if chunk:
            notifier._send_raw(chunk)

    return len(rows)


def print_stats(conn) -> None:
    print("\n=== leads by status ===")
    for row in conn.execute(
        "SELECT status, COUNT(*) n FROM leads GROUP BY status ORDER BY n DESC"
    ):
        print(f"  {row['status']:16} {row['n']}")
    print("=== leads by source ===")
    for row in conn.execute(
        "SELECT source, COUNT(*) n FROM leads GROUP BY source ORDER BY n DESC"
    ):
        print(f"  {row['source']:20} {row['n']}")
    if os.environ.get("GITHUB_ACTIONS"):
        # the repo is public, so its workflow logs are too: lead summaries and
        # post URLs were being printed there after every pass (found 2026-11-16)
        return
    print("=== top scored ===")
    for row in conn.execute(
        "SELECT score, source, substr(replace(summary,char(10),' '),1,80) s, url "
        "FROM leads WHERE score IS NOT NULL ORDER BY score DESC, id DESC LIMIT 10"
    ):
        try:
            print(f"  [{row['score']}] {row['source']}: {row['s']}\n      {row['url']}")
        except UnicodeEncodeError:
            print(f"  [{row['score']}] {row['source']}: <non-ascii summary>\n      {row['url']}")


def print_funnel(conn, days: int = 30) -> None:
    """Counts only (safe for the public workflow log): where each source's posts
    die - gate, scoring, threshold - and whether outbound is producing."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    print(f"=== funnel, last {days}d: fetched / passed gate / scored / >=6 / pushed ===")
    rows = conn.execute(
        "SELECT CASE WHEN instr(source,'/') THEN substr(source,1,instr(source,'/')-1) "
        "ELSE source END root, COUNT(*) n, "
        "SUM(status NOT IN ('gated_out','duplicate','partnership')) passed, "
        "SUM(score IS NOT NULL) scored, SUM(score >= 6) good, "
        "SUM(notified_at IS NOT NULL) pushed "
        "FROM leads WHERE fetched_at >= ? GROUP BY root ORDER BY good DESC, n DESC",
        (since,)).fetchall()
    for r in rows:
        print(f"  {r['root']:16} {r['n']:6} {r['passed'] or 0:6} {r['scored'] or 0:6} "
              f"{r['good'] or 0:5} {r['pushed'] or 0:5}")
    day = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    print("unscored backlog:", conn.execute(
        "SELECT COUNT(*) FROM leads WHERE status='scored' AND score IS NULL").fetchone()[0],
        "| fresh (24h):", conn.execute(
        "SELECT COUNT(*) FROM leads WHERE status='scored' AND score IS NULL AND fetched_at >= ?", (day,)).fetchone()[0])
    pros = conn.execute("SELECT status, COUNT(*) FROM prospects GROUP BY status").fetchall()
    print("prospects:", dict((p[0], p[1]) for p in pros) or "none",
          "| last outbound batch:", db.kv_get(conn, "outbound_last_batch", "") or "never")


def main() -> None:
    setup_logging()
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--test-telegram", action="store_true")
    ap.add_argument("--score-test", metavar="TEXT")
    ap.add_argument("--digest-now", action="store_true")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--funnel", nargs="?", const=30, type=int, metavar="DAYS",
                    help="per-source funnel counts (fetched/gate/scored/good/pushed)")
    ap.add_argument("--export-csv", nargs="?", const="leads.csv", metavar="PATH",
                    help="export leads to CSV (default leads.csv)")
    ap.add_argument("--export-html", nargs="?", const="leads.html", metavar="PATH",
                    help="export a filterable HTML lead browser (default leads.html)")
    ap.add_argument("--min-score", type=int, default=0,
                    help="with --export-csv/--export-html: only leads scoring >= N")
    ap.add_argument("--score-backlog", nargs="?", const=300, type=int, metavar="N",
                    help="score up to N stored-unscored leads (run after adding a Gemini key)")
    ap.add_argument("--reply-check", action="store_true",
                    help="verify the Reddit reply setup is safe before enabling it")
    ap.add_argument("--replies", action="store_true",
                    help="list pending/failed/sent auto-replies")
    ap.add_argument("--approve-reply", metavar="IDS|all",
                    help="approve+send drafted replies, e.g. --approve-reply 3 or 'all'")
    ap.add_argument("--reply-test", type=int, metavar="LEAD_ID",
                    help="dry-run: draft a reply for one lead, print it, send nothing")
    ap.add_argument("--verify-links", nargs="?", const=60, type=int, metavar="N",
                    help="check the top N leads' URLs and gate the dead ones")
    ap.add_argument("--outbound-dry-run", action="store_true",
                    help="print today's outbound prospect batch + drafts without sending/saving")
    ap.add_argument("--regate", action="store_true",
                    help="re-run the (stricter) keyword classifier over stored candidates")
    ap.add_argument("--include-partnerships", action="store_true",
                    help="with exports: include the low-priority partnership bucket")
    ap.add_argument("--morning-report", nargs="?", const="MORNING_REPORT.md",
                    metavar="PATH",
                    help="markdown table of leads found in the last --hours (default 14)")
    ap.add_argument("--hours", type=int, default=14,
                    help="with --morning-report: look-back window in hours")
    ap.add_argument("--notify", action="store_true",
                    help="with --morning-report: also push the top rows to Telegram")
    ap.add_argument("--only", metavar="JOBS",
                    help="run only these jobs, comma-separated, in a --once pass or the "
                         "loop (e.g. --only aijobs,companies,telegram; the home Reddit "
                         "trickle is --only reddit_trickle,cloud_sync)")
    ap.add_argument("--skip", metavar="JOBS",
                    help="skip these jobs, comma-separated (--once or the loop)")
    ap.add_argument("--wa-pass", action="store_true",
                    help="one WhatsApp phone pass: join <=1 group, read unread groups, "
                         "ingest (local; run by wa_pass.bat every 2h)")
    args = ap.parse_args()

    if args.wa_pass:
        # Pull first: the night hunt commits a fresh whatsapp_top50.md every
        # morning, and that file is the join list.
        import subprocess
        subprocess.run(["git", "pull", "--ff-only", "-q"], cwd=config.BASE_DIR,
                       capture_output=True, timeout=120)
        conn = db.connect()
        run_job_safe(conn, "whatsapp_phone", job_whatsapp_read)
        run_job_safe(conn, "outbound_local", job_outbound_local)
        run_job_safe(conn, "scorecard", job_scorecard)
        return
    if args.test_telegram:
        ok = notifier.send_test()
        print("Telegram:", "OK" if ok else "not configured / failed (see agent.log)")
        return
    if args.score_test:
        import scorer
        from models import Lead
        s = scorer.score_lead(Lead(source="test", url="https://example.com", raw_text=args.score_test))
        print(s if s else "No LLM backend configured (set GEMINI_API_KEY or LLM_BACKEND=ollama)")
        return
    if args.digest_now:
        conn = db.connect()
        rows = db.digest_pending(conn)
        if notifier.send_digest(rows):
            for r in rows:
                db.set_status(conn, r["id"], "digested")
        print(f"digest sent: {len(rows)} leads")
        return
    if args.stats:
        print_stats(db.connect())
        return
    if args.funnel is not None:
        print_funnel(db.connect(), args.funnel)
        return
    if args.export_csv:
        n = export_csv(db.connect(), args.export_csv, args.min_score,
                       args.include_partnerships)
        print(f"exported {n} leads -> {args.export_csv}")
        return
    if args.export_html:
        n = export_html(db.connect(), args.export_html, args.min_score,
                        args.include_partnerships)
        print(f"exported {n} leads -> {args.export_html}")
        return
    if args.verify_links is not None:
        import linkcheck
        print(linkcheck.verify(db.connect(), limit=args.verify_links))
        return
    if args.outbound_dry_run:
        import outbound
        c = db.connect()
        import outbound_news
        print(f"backfilled {outbound.backfill(c)} prospect(s), "
              f"{outbound_news.run(c)} from funding news")
        outbound.run(c, dry_run=True)
        return
    if args.regate:
        regate(db.connect())
        return
    if args.score_backlog is not None:
        score_backlog(db.connect(), args.score_backlog)
        return
    if args.reply_check:
        import replier
        ok, why = replier.preflight()
        print(("READY: " if ok else "NOT READY: ") + why)
        print(f"mode        : {config.REPLY_MODE} (nothing sends without --approve-reply)")
        print(f"via         : {config.REDDIT_REPLY_VIA}")
        print(f"enabled     : {config.REPLY_ENABLED}")
        print(f"min score   : {config.REPLY_MIN_SCORE} | daily cap: {config.REPLY_DAILY_CAP}")
        print(f"blocked subs: {sorted(config.REDDIT_NO_REPLY_SUBS)[:6]} ...")
        return
    if args.replies:
        print_replies(db.connect())
        return
    if args.approve_reply:
        approve_replies(db.connect(), args.approve_reply)
        return
    if args.reply_test:
        reply_test(db.connect(), args.reply_test)
        return
    if args.morning_report:
        n = morning_report(db.connect(), args.morning_report, args.hours,
                           args.min_score or config.DIGEST_THRESHOLD, args.notify)
        print(f"morning report: {n} leads -> {args.morning_report}")
        return
    if args.once:
        run_once(only=args.only, skip=args.skip)
        return
    run_forever(only=args.only, skip=args.skip)


if __name__ == "__main__":
    main()
