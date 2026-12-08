"""Discourse forum job categories - clients asking for a builder where the
tool's own community hangs out (Make.com "Hire Help", n8n "Jobs", OpenCV "Gigs
and Jobs", ...). Probed 2026-12-08: every one serves `/c/<slug>/<id>.json` and
`/t/<id>.json` logged-out, posts carry a real creation date, and most asks have
0-5 replies - a direct channel with almost no competition.

One generic fetcher over config.DISCOURSE_FEEDS. Per feed: read the category's
topic list, then fetch the first post of each topic that is newer than the
feed's cursor (kv `discourse_<label>` = highest topic id handled; ids grow
forum-wide). The first run takes only topics from the last DISCOURSE_FIRST_DAYS.

Not filtered here: pinned guideline topics are skipped, everything else goes to
the gate. n8n marks every Jobs topic `closed` (replies off, contact by DM), so
`closed` says nothing about the job.
"""
from __future__ import annotations

import html
import logging
import re
import time
from datetime import datetime, timedelta, timezone

import config
from models import Lead

log = logging.getLogger("discourse")

_TAG_RE = re.compile(r"<[^>]+>")
_BLOCK_RE = re.compile(r"</(p|div|li|h\d|pre|blockquote|tr)>|<br\s*/?>", re.I)


def _clean(cooked: str) -> str:
    text = _TAG_RE.sub(" ", _BLOCK_RE.sub("\n", cooked or ""))
    text = html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def _when(iso: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat((iso or "").replace("Z", "+00:00"))
    except ValueError:
        return None


def _note_result(conn, label: str, ok: bool) -> None:
    """Consecutive failures per feed; raise at the threshold so run_job_safe
    alerts (same idea as reddit_fetcher._note_feed_result)."""
    import db
    key = f"discourse_fail_{label}"
    if ok:
        if db.kv_get(conn, key, "0") != "0":
            db.kv_set(conn, key, "0")
        return
    n = int(db.kv_get(conn, key, "0") or 0) + 1
    db.kv_set(conn, key, str(n))
    if n % config.DISCOURSE_FAIL_ALERT == 0:
        raise RuntimeError(f"Discourse feed {label} failed {n} times in a row")


def _feed(client, conn, label: str, base: str, path: str, must_re) -> list[Lead]:
    import db
    r = client.get(f"{base}{path}")
    r.raise_for_status()
    topics = (r.json().get("topic_list") or {}).get("topics") or []
    key = f"discourse_{label}"
    cursor = int(db.kv_get(conn, key, "0") or 0)
    floor = datetime.now(timezone.utc) - timedelta(days=config.DISCOURSE_FIRST_DAYS)
    fresh = []
    for t in topics:
        if t.get("pinned") or t.get("archived") or not t.get("id"):
            continue
        created = _when(t.get("created_at"))
        if t["id"] <= cursor or (created and created < floor):
            continue
        if must_re is not None and not must_re.search(t.get("title") or ""):
            continue
        fresh.append((t["id"], t, created))
    fresh.sort(key=lambda x: x[0])
    leads: list[Lead] = []
    done = cursor
    broke = False
    for tid, t, created in fresh[:config.DISCOURSE_TOPICS_PER_FEED]:
        time.sleep(config.DISCOURSE_GAP_SECONDS)
        d = client.get(f"{base}/t/{tid}.json")
        if d.status_code != 200:
            log.warning("discourse %s topic %s -> HTTP %d", label, tid, d.status_code)
            broke = True                # keep the cursor here; retry next run
            break
        posts = ((d.json().get("post_stream") or {}).get("posts") or [])
        first = posts[0] if posts else {}
        body = _clean(first.get("cooked") or "")
        title = (t.get("title") or "").strip()
        leads.append(Lead(
            source=f"discourse/{label}",
            url=f"{base}/t/{t.get('slug') or 'topic'}/{tid}",
            raw_text=f"{title}\n\n{body}"[:4000],
            author=first.get("username") or None,
            posted_at=created,
        ))
        done = tid
    # topics filtered out by must_re are older than what was handled: skip past
    # them too when nothing is left waiting, so the list is not re-read forever
    if not broke and len(fresh) <= config.DISCOURSE_TOPICS_PER_FEED and topics:
        done = max([done] + [t["id"] for t in topics if t.get("id") and not t.get("pinned")])
    if done != cursor:
        db.kv_set(conn, key, str(done))
    return leads


def fetch(conn) -> list[Lead]:
    import httpx

    headers = {"User-Agent": config.USER_AGENT, "Accept": "application/json"}
    leads: list[Lead] = []
    with httpx.Client(headers=headers, timeout=25, follow_redirects=True) as client:
        for i, (label, base, path, must) in enumerate(config.DISCOURSE_FEEDS):
            if i:
                time.sleep(config.DISCOURSE_GAP_SECONDS)
            try:
                got = _feed(client, conn, label, base, path, must)
            except Exception as e:
                log.error("discourse %s failed: %s", label, str(e)[:120])
                _note_result(conn, label, False)
                continue
            _note_result(conn, label, True)
            if got:
                log.info("discourse %s: %d new topics", label, len(got))
            leads.extend(got)
    log.info("Discourse: fetched %d new topics", len(leads))
    return leads
