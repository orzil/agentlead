"""Client asks found through a search API: public LinkedIn POSTS ("looking for a
freelance computer-vision engineer") and Facebook group posts, neither of which
has a logged-out listing of its own.

Tavily is the one search API still free every month without a card (checked
2026-12-08: 1,000 credits a month, a basic search costs 1; Google's Custom
Search API is closed to new users, Brave needs a card, public SearXNG instances
answer 429). It is an API with a key, so unlike DuckDuckGo scraping it is safe
from any IP. No key (TAVILY_API_KEY) -> the job is a no-op.

Budget: WEBSEARCH_DAILY_CAP queries a day, counted in kv `websearch_day`; the
query rotation's cursor is kv `websearch_cursor`.

TRIAL (2026-12-08): result quality could not be measured without a key. Check
the funnel a week after the key is set; if it gave no lead >=6, switch it off
(WEBSEARCH_ENABLED=0) and record that in PROJECT_STATUS.md.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timedelta, timezone

import config
import db
from fetchers.fbsearch_fetcher import canonical_post_url
from models import Lead

log = logging.getLogger("websearch")

API = "https://api.tavily.com/search"
_LI_POST_RE = re.compile(r"linkedin\.com/(posts/|feed/update/|pulse/)", re.I)


def _li_url(url: str) -> str | None:
    """A LinkedIn post URL without its tracking query, or None for anything
    that is not a post (profiles, company pages, job listings)."""
    if not _LI_POST_RE.search(url or "") or "/pulse/" in url:
        return None
    return url.split("?", 1)[0].rstrip("/")


def _is_ask(text: str) -> bool:
    """A post is a candidate only when it is in the domain AND someone is being
    sought. The `linkedin` root is a DOMAIN_REQUIRED job-board source in the
    gate, which would pass any post that merely mentions AI; and the loose
    Facebook gate passes on an engagement word alone, which for a search query
    like "דרוש פרילנסר" means delivery drivers and flats for sale (dry run
    2026-12-09: 134 gate survivors, about a third of them that kind)."""
    return bool(config.DOMAIN_RE.search(text)
                and (config.HIRE_INTENT_RE.search(text) or config.CLIENT_ASK_RE.search(text)
                     or config.ENGAGE_RE.search(text)))


_LI_ACTIVITY_RE = re.compile(r"activity[-:](\d{19})")
# Facebook's own age marker when the snippet carries it: "5w · Public"
_FB_AGE_RE = re.compile(r"(?<![\w.])(\d{1,2})\s?(h|hrs?|d|w|mo|y)\s*·")
_FB_AGE_DAYS = {"h": 0, "hr": 0, "hrs": 0, "d": 1, "w": 7, "mo": 30, "y": 365}


def _li_posted(url: str) -> datetime | None:
    """A LinkedIn activity id carries its creation time: the top 41 bits are
    milliseconds since the epoch. The search API returns no date, and its
    time_range is loose, so this is the only reliable age for a post."""
    m = _LI_ACTIVITY_RE.search(url or "")
    if not m:
        return None
    try:
        return datetime.fromtimestamp((int(m.group(1)) >> 22) / 1000, tz=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def lead_from(kind: str, res: dict) -> Lead | None:
    """One search result -> Lead, or None when it is not a fresh, in-domain ask."""
    text = f"{res.get('title') or ''}\n\n{res.get('content') or ''}".strip()
    if len(text) < 40 or not _is_ask(text):
        return None
    now = datetime.now(timezone.utc)
    if kind == "facebook":
        url = canonical_post_url(res.get("url") or "")
        if not url:
            return None
        posted = None
        m = _FB_AGE_RE.search(text)
        if m:
            days = int(m.group(1)) * _FB_AGE_DAYS[m.group(2)]
            if days > config.WEBSEARCH_MAX_AGE_DAYS:
                return None
            posted = now - timedelta(days=days)
        return Lead(source="facebook/search", url=url, raw_text=text[:3000], posted_at=posted)
    url = _li_url(res.get("url") or "")
    if not url:
        return None
    posted = _li_posted(url)
    if posted is None or (now - posted).days > config.WEBSEARCH_MAX_AGE_DAYS:
        return None                 # undated LinkedIn post: cannot tell 2 days from 2 years
    return Lead(source="linkedin/post", url=url, raw_text=text[:3000], posted_at=posted)


def _budget(conn, want: int) -> int:
    """How many of `want` queries today's budget still allows."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    day, _, used = (db.kv_get(conn, "websearch_day", "") or "").partition(":")
    used_n = int(used or 0) if day == today else 0
    return max(0, min(want, config.WEBSEARCH_DAILY_CAP - used_n))


def _spend(conn, n: int) -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    day, _, used = (db.kv_get(conn, "websearch_day", "") or "").partition(":")
    used_n = int(used or 0) if day == today else 0
    db.kv_set(conn, "websearch_day", f"{today}:{used_n + n}")


def fetch(conn) -> list[Lead]:
    import httpx

    if not (config.TAVILY_API_KEY and config.WEBSEARCH_ENABLED):
        return []
    queries = config.websearch_queries()
    n = _budget(conn, config.WEBSEARCH_QUERIES_PER_RUN)
    if not n or not queries:
        log.info("websearch: daily budget spent")
        return []
    cursor = int(db.kv_get(conn, "websearch_cursor", "0") or 0) % len(queries)
    batch = [queries[(cursor + i) % len(queries)] for i in range(n)]
    leads: list[Lead] = []
    seen: set[str] = set()
    done = 0
    try:
        # the key goes in a header; keep httpx logging off INFO anyway
        with httpx.Client(timeout=30, headers={
                "Authorization": f"Bearer {config.TAVILY_API_KEY}"}) as client:
            for i, (kind, domain, q) in enumerate(batch):
                if i:
                    time.sleep(2)
                r = client.post(API, json={
                    "query": q, "search_depth": "basic", "max_results": 10,
                    "include_domains": [domain], "time_range": config.WEBSEARCH_TIME_RANGE})
                r.raise_for_status()     # 401 bad key / 429-432 quota -> job alert
                done += 1
                found = 0
                for res in r.json().get("results") or []:
                    lead = lead_from(kind, res)
                    if lead is None or lead.url in seen:
                        continue
                    seen.add(lead.url)
                    leads.append(lead)
                    found += 1
                log.info("  %-9s %-50s -> %d", kind, q[:50], found)
    finally:
        if done:
            _spend(conn, done)
            db.kv_set(conn, "websearch_cursor", str((cursor + done) % len(queries)))
    log.info("websearch: %d lead(s) from %d quer(y/ies)", len(leads), done)
    return leads
