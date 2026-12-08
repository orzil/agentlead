"""Local receiver for the AgentLead bell reader (fb_bell_ext/), 2026-11-22 TEST.

Facebook pushes no group posts to email, phone or desktop (all measured), but the
bell page facebook.com/notifications lists "Now in <group>: "<first ~50 chars>...""
within minutes for groups set to "All posts". The Chrome extension in Or's own
browser reads that page and POSTs the entries here.

Each new group-post entry posted within FRESH_MINUTES becomes a Lead
(`facebook/<group>`, post URL, snippet) and goes through pipeline.ingest.
Everything is logged to fb_bell.log (gitignored) for the test.

    python -X utf8 fb_bell.py            # serve on 127.0.0.1:8765
    python -X utf8 fb_bell.py --stats    # summarise fb_bell.log
"""
from __future__ import annotations

import json
import logging
import queue
import re
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config

HOST, PORT = "127.0.0.1", 8765
# Entries older than this are logged, not ingested. 24 h, not 1 h: no safety-net reloads run
# 23:30-07:00, so the morning reload is the catch-up for the night, and Facebook sometimes
# adds a bell entry hours after the post (an 8 h old one arrived live, 2026-11-22). URL dedup
# in db.insert_lead stops a second push when old entries are re-sent.
FRESH_MINUTES = 24 * 60
LOG_FILE = config.BASE_DIR / "fb_bell.log"
EXT_MANIFEST = config.BASE_DIR / "fb_bell_ext" / "manifest.json"
# Dark-gap alert (2026-11-24): the laptop was asleep or offline 09:12-14:35 and two
# posts Or wanted within a minute were missed with no sign anything was down. When the
# page loads again after a gap with more than DARK_ALERT_MIN minutes inside the
# watched day (DAY_START-DAY_END, the extension's reload window), Telegram says so.
DARK_ALERT_MIN = 45
DAY_START, DAY_END = (7, 0), (23, 30)

log = logging.getLogger("fb_bell")
_jobs: "queue.Queue[dict]" = queue.Queue()
_seen: set[str] = set()


def _minutes(ago: str) -> float | None:
    """'42m' -> 42, '1h' -> 60, 'Just now' -> 0; None when unknown."""
    a = (ago or "").strip().lower()
    if a in ("just now", "now"):
        return 0
    m = re.fullmatch(r"(\d+)\s*([smhdwy])", a)
    if not m:
        return None
    return int(m.group(1)) * {"s": 1 / 60, "m": 1, "h": 60, "d": 1440, "w": 10080, "y": 525600}[m.group(2)]


# the entry's tail: the age label, sometimes followed by " · 1 reaction · 9 comments"
# (measured 2026-11-22), in which case the extension's `ago` is empty
_TAIL_RE = re.compile(r"\s*(just now|now|\d+\s*[smhdwy])(\s*·[^·]*)*\s*$", re.I)


def _age(e: dict) -> str:
    if e.get("ago"):
        return e["ago"]
    m = _TAIL_RE.search(e.get("text") or "")
    return m.group(1) if m else ""


def _snippet(e: dict) -> str:
    """The post's first ~50 chars: the text after the bold group name (or after the first
    ': "' when the bold run is only part of the name), minus the trailing age label."""
    text, group = e.get("text") or "", e.get("group") or ""
    after = text.split(group, 1)[1] if group and group in text else text
    if ': "' in after:
        after = after.split(': "', 1)[1]
    after = _TAIL_RE.sub("", after)
    return after.strip().lstrip(":").strip().strip('"').strip()


AGGREGATE_RE = re.compile(r"^has (a|\d+) new posts?\.?$", re.I)


def to_lead(e: dict):
    """One Lead per entry that shows post text. `multi_permalinks` is a comma list
    (newest first, measured 2026-11-22): the snippet is the first post's. Entries
    that only say "has N new posts." carry no text to score and return None."""
    from models import Lead
    ids = re.findall(r"\d+", e.get("post") or "")
    post = ids[0] if ids else ""
    gpath = re.match(r"/groups/([^/?#]+)", e.get("path") or "")
    if not (post and gpath and e.get("notif_t") == "group_activity"):
        return None
    if not _snippet(e) or AGGREGATE_RE.match(_snippet(e)):
        return None
    group = re.sub(r"[‎‏/]", "", e.get("group") or "").strip()[:60]
    return Lead(source=f"facebook/{group}" if group else "facebook",
                url=post_url(gpath.group(1), post), raw_text=_snippet(e))


def post_url(slug: str, post: str) -> str:
    return f"https://www.facebook.com/groups/{slug}/posts/{post}"


def hidden_posts(e: dict) -> tuple[str, list[str]] | None:
    """(group slug, post ids) of the posts in an entry that come with NO text: every
    post of a bundle but the newest, or all of a "has N new posts." entry. Only for
    config.FB_BELL_LINK_GROUPS, where a client may be asking (2026-11-24: the two Claude
    asks Or wanted sat inside one 4-post bundle, after the bell showed only the newest)."""
    gpath = re.match(r"/groups/([^/?#]+)", e.get("path") or "")
    ids = re.findall(r"\d+", e.get("post") or "")
    if not (gpath and ids and e.get("notif_t") == "group_activity"
            and gpath.group(1) in config.FB_BELL_LINK_GROUPS):
        return None
    rest = ids[1:] if to_lead(e) else ids
    return (gpath.group(1), rest) if rest else None


# --- feed reader (2026-12-01) ---------------------------------------------------
# The extension opens each config.FB_FEED_GROUPS group newest-first and POSTs the
# posts' visible text. Posts are keyed by a hash of their opening text (most carry
# no permalink until hovered). A group's first visit only records what is already
# there; after that, anything unseen is new since the last visit, so fresh.
FEED_SEEN_KV = "fb_feed_seen:"
FEED_EMPTY_KV = "fb_feed_empty:"
FEED_EMPTY_ALERT = 3        # visits in a row with no posts -> one Telegram line
_SEE_MORE_RE = re.compile(r"[\s…\.]*(See more|See More|עוד|הצג עוד|ראה עוד)\s*$")


def feed_text(text: str) -> str:
    return _SEE_MORE_RE.sub("", re.sub(r"[‎‏‪-‮]", "", text or "")).strip()


def feed_key(text: str) -> str:
    import hashlib
    norm = re.sub(r"\s+", " ", feed_text(text))[:120]
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"(\.\.\.|…)\s*$", "", t or "")).strip()


def _earlier_copy(conn, source_root: str, text: str, link: str = ""):
    """A stored lead that is this same post: same permalink, or a bell snippet the
    new text starts with (or vice versa). Returns (id, status, raw_text) or None."""
    if link:
        pid = re.search(r"/posts/(\d+)", link)
        row = conn.execute(
            "SELECT id, status, raw_text FROM leads WHERE url=? OR (? <> '' AND extra_urls LIKE ?)",
            (link, pid.group(1) if pid else "", f"%/posts/{pid.group(1) if pid else 'x'}%")).fetchone()
        if row:
            return row
    new = _norm(text)
    if len(new) < 25:
        return None
    since =datetime.fromtimestamp(time.time() - 2 * 86400, timezone.utc).isoformat()
    for row in conn.execute("SELECT id, status, raw_text FROM leads WHERE source LIKE ? "
                            "AND fetched_at > ? ORDER BY id DESC LIMIT 300",
                            (source_root + "/%", since)):
        old = _norm(row["raw_text"])
        if len(old) >= 25 and (new.startswith(old[:120]) or old.startswith(new[:120])):
            return row
    return None


_PUSHED = ("notified", "question_notified", "handled")


def _ingest_feed_post(conn, lead) -> str:
    """Ingest one feed post, or upgrade the bell snippet it expands."""
    import db
    import pipeline
    link = lead.url if "/posts/" in lead.url else ""
    row = _earlier_copy(conn, "facebook", lead.raw_text, link)
    if row is None:
        return pipeline.ingest(conn, lead)
    if row["status"] in _PUSHED or len(row["raw_text"] or "") >= len(lead.raw_text):
        return "duplicate"
    # the bell had only ~50 chars of this post and it was not pushed: score the real text
    conn.execute("UPDATE leads SET raw_text=?, url=CASE WHEN ? <> '' THEN ? ELSE url END, "
                 "url_hash=CASE WHEN ? <> '' THEN ? ELSE url_hash END WHERE id=?",
                 (lead.raw_text, link, link, link, db.url_hash(link) if link else "", row["id"]))
    conn.commit()
    return "upgraded:" + pipeline.process(conn, row["id"], lead)


HIDDEN_ALERT_MIN = 30       # daytime minutes of hidden=True visits before one alert


def _note_hidden(conn, hidden: bool, now: float) -> None:
    """One Telegram line when the reader window has been hidden for a while.
    2026-12-07/08: ~22 h of hidden=True visits (0-1 posts each) went unnoticed.
    Chrome renders nothing in a hidden window, so the feed reader is blind."""
    import db
    import notifier
    since = float(db.kv_get(conn, "fb_feed_hidden_since") or 0)
    if not hidden:
        if since:
            db.kv_set(conn, "fb_feed_hidden_since", "0")
        return
    if not since:
        db.kv_set(conn, "fb_feed_hidden_since", str(now))
        return
    if (_day_minutes(since, now) >= HIDDEN_ALERT_MIN
            and db.kv_get(conn, "fb_feed_hidden_alerted") != str(since)):
        sent = notifier._send_raw(
            "⚠️ Facebook feed reader is blind: its Chrome window has been hidden since "
            f"{datetime.fromtimestamp(since).strftime('%H:%M')}. Un-minimize the small "
            "Facebook window, or restart Chrome from the taskbar shortcut.")
        if sent:
            db.kv_set(conn, "fb_feed_hidden_alerted", str(since))
        log.info("hidden-window alert sent=%s", bool(sent))


def _ingest_feed(conn, job: dict) -> None:
    import db
    import notifier
    from models import Lead
    _note_hidden(conn, bool(job.get("hidden")), time.time())
    slug, name = job["slug"], job.get("name") or job["slug"]
    posts = [p for p in job.get("posts") or [] if len(feed_text(p.get("text") or "")) >= 25]
    empty = int(db.kv_get(conn, FEED_EMPTY_KV + slug) or 0)
    if not posts:
        empty += 1
        db.kv_set(conn, FEED_EMPTY_KV + slug, str(empty))
        log.info("feed %s: no posts (%d in a row, hidden=%s)", slug, empty, job.get("hidden"))
        if empty == FEED_EMPTY_ALERT:
            notifier._send_raw(f"⚠️ Facebook feed reader: <b>{slug}</b> showed no posts "
                               f"{empty} visits in a row (left the group? private?).")
        return
    db.kv_set(conn, FEED_EMPTY_KV + slug, "0")
    raw_seen = db.kv_get(conn, FEED_SEEN_KV + slug)
    keyed = [(feed_key(p["text"]), p) for p in posts]
    if not raw_seen:        # kv_get gives "" for a key never set
        db.kv_set(conn, FEED_SEEN_KV + slug, json.dumps([k for k, _ in keyed]))
        log.info("feed %s: first visit, %d posts recorded as already seen", slug, len(keyed))
        return
    seen = json.loads(raw_seen or "[]")
    seen_set = set(seen)
    new = [(k, p) for k, p in keyed if k not in seen_set]
    group = re.sub(r"[‎‏/]", "", name).strip()[:60]
    for k, p in new:
        text = feed_text(p["text"])
        link = (p.get("link") or "").split("?")[0]
        if not re.match(r"https://www\.facebook\.com/groups/[^/]+/(posts|permalink)/\d+", link):
            link = ""
        lead = Lead(source=f"facebook/{group}", raw_text=text,
                    url=link or f"https://www.facebook.com/groups/{slug}/#p{k}")
        try:
            status = _ingest_feed_post(conn, lead)
        except Exception as ex:
            status = f"error {ex}"
        log.info("feed ingest %s | %s | %s", status, slug, text[:60].replace("\n", " "))
    db.kv_set(conn, FEED_SEEN_KV + slug, json.dumps((seen + [k for k, _ in new])[-500:]))
    log.info("feed %s: %d posts, %d new, hidden=%s", slug, len(keyed), len(new), job.get("hidden"))


def _day_minutes(start: float, end: float) -> float:
    """Minutes of [start, end] (epoch seconds) that fall inside DAY_START-DAY_END local time."""
    total = 0.0
    day = datetime.fromtimestamp(start).replace(hour=0, minute=0, second=0, microsecond=0)
    while day.timestamp() < end:
        lo = day.replace(hour=DAY_START[0], minute=DAY_START[1]).timestamp()
        hi = day.replace(hour=DAY_END[0], minute=DAY_END[1]).timestamp()
        total += max(0.0, min(end, hi) - max(start, lo)) / 60
        day = datetime.fromtimestamp(day.timestamp() + 26 * 3600).replace(hour=0, minute=0)
    return total


def dark_gap_text(last_ok: float, now: float) -> str | None:
    """The Telegram line for a dark gap, or None when the gap does not matter."""
    if not last_ok or _day_minutes(last_ok, now) < DARK_ALERT_MIN:
        return None
    a, b = datetime.fromtimestamp(last_ok), datetime.fromtimestamp(now)
    since = a.strftime("%H:%M") if a.date() == b.date() else a.strftime("%d/%m %H:%M")
    return (f"⚠️ Facebook group watch was down {since}–{b.strftime('%H:%M')} "
            "(laptop asleep or offline). Bell entries from that window are being read now, "
            "late; check the client groups by hand if something was urgent.")


def _on_ok(conn, at: float) -> None:
    """The bell page arrived (a load or a live batch): alert once on a dark gap."""
    import db
    import notifier
    pending = db.kv_get(conn, "fb_bell_dark_pending")
    text = pending or dark_gap_text(float(db.kv_get(conn, "fb_bell_last_ok") or 0), at)
    if text:
        sent = notifier._send_raw(text)
        db.kv_set(conn, "fb_bell_dark_pending", "" if sent else text)
        log.info("dark gap alert sent=%s | %s", bool(sent), text[:80])
    db.kv_set(conn, "fb_bell_last_ok", str(at))


def _worker() -> None:
    import db
    import notifier
    import pipeline
    conn = db.connect()
    while True:
        job = _jobs.get()
        try:
            if job["type"] == "ok":
                _on_ok(conn, job["at"])
                continue
            if job["type"] == "feed":
                _ingest_feed(conn, job)
                continue
            if job["type"] == "blocked":
                notifier._send_raw("⚠️ Facebook bell reader STOPPED for 3 days: "
                                   f"{job.get('reason', '')[:80]}")
                db.kv_set(conn, "fb_bell_blocked_at", str(time.time()))
                continue
            lead = job["lead"]
            # the feed reader may already hold this post with its full text
            row = _earlier_copy(conn, "facebook", lead.raw_text, lead.url)
            if row is not None and len(row["raw_text"] or "") > len(lead.raw_text):
                log.info("ingest duplicate (feed had it) | %s | %s", lead.source[:40], lead.raw_text[:60])
                continue
            status = pipeline.ingest(conn, lead)
            log.info("ingest %s | %s | %s", status, lead.source[:40], lead.raw_text[:60])
        except Exception as ex:      # never let one bad entry kill the receiver
            log.error("worker error: %s", ex)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):      # silence the default stderr access log
        pass

    def do_OPTIONS(self):
        origin = self.headers.get("Origin", "")
        self.send_response(204 if origin.startswith("chrome-extension://") else 403)
        if origin.startswith("chrome-extension://"):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-AgentLead-Bell")
        self.end_headers()

    def do_POST(self):
        origin = self.headers.get("Origin", "")
        if self.path != "/fb" or self.headers.get("X-AgentLead-Bell") != "1" or (
                origin and not origin.startswith("chrome-extension://")):
            self.send_response(403); self.end_headers(); return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
        except ValueError:
            self.send_response(400); self.end_headers(); return
        self.send_response(204); self.end_headers()
        handle(body)

    def do_GET(self):
        # the extension compares this with its own version and reloads itself when
        # the files on disk are newer (unpacked extensions never do that by themselves)
        if self.path == "/feed-groups":
            # which groups the feed reader visits, and how often - edited in config.py
            data = json.dumps({"groups": config.FB_FEED_GROUPS, "gap_min": config.FB_FEED_GAP_MIN,
                               "scrolls": config.FB_FEED_SCROLLS}).encode()
        elif self.path == "/ext-version":
            try:
                version = json.loads(EXT_MANIFEST.read_text(encoding="utf-8")).get("version", "")
            except (OSError, ValueError):
                version = ""
            data = json.dumps({"version": version}).encode()
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def handle(body: dict) -> None:
    kind = body.get("type")
    if kind == "heartbeat":
        state = body.get("state")
        log.info("heartbeat %s%s", state, f" n={body['n']}" if "n" in body else "")
        if state == "loaded":
            _jobs.put({"type": "ok", "at": time.time()})
    elif kind == "blocked":
        log.warning("BLOCKED %s %s", body.get("reason"), (body.get("url") or "")[:80])
        _jobs.put({"type": "blocked", "reason": body.get("reason") or ""})
    elif kind == "entries":
        entries = body.get("entries") or []
        new = 0
        hidden = []
        for e in entries:
            # Facebook updates a group's bundle IN PLACE: same notif_id, a new newest post
            # and snippet. Keyed on notif_id alone, every update after the first was ignored
            # (2026-11-24), so the key carries the post list too.
            if not e.get("notif_id"):
                continue
            key = f"{e['notif_id']}:{e.get('post') or ''}"
            if key in _seen:
                continue
            _seen.add(key)
            new += 1
            age = _minutes(_age(e))
            lead = to_lead(e)
            # an unparsed age on an unread entry is treated as new: dropping a fresh post costs
            # more than re-scoring an old one (URL dedup stops a second push)
            fresh = (age <= FRESH_MINUTES) if age is not None else bool(e.get("unread"))
            if age is None:
                log.info("no-age text tail: %s", (e.get("text") or "")[-40:])
            log.info("entry via=%s ago=%s t=%s fresh=%s posts=%d lead=%s | %s | %s", body.get("via"),
                     _age(e), e.get("notif_t"), fresh, len(re.findall(r"\d+", e.get("post") or "")),
                     bool(lead), (e.get("group") or "")[:40], _snippet(e)[:60])
            if lead and fresh:
                _jobs.put({"type": "lead", "lead": lead})
            hp = hidden_posts(e) if fresh else None
            if hp:
                hidden.append(hp)
        # posts the bell showed with no text: counted, never pushed (2026-12-01 - a
        # bare link is not a lead; the feed reader reads these groups with text)
        log.info("batch via=%s entries=%d new=%d hidden=%d", body.get("via"), len(entries), new,
                 sum(len(ids) for _, ids in hidden))
        _jobs.put({"type": "ok", "at": time.time()})
    elif kind == "feed":
        log.info("feed visit %s posts=%d hidden=%s steps=%s", body.get("slug"),
                 len(body.get("posts") or []), body.get("hidden"), body.get("steps"))
        if body.get("slug") in config.FB_FEED_GROUPS:
            _jobs.put({"type": "feed", "slug": body["slug"], "name": body.get("name"),
                       "posts": body.get("posts") or [], "hidden": body.get("hidden")})


def serve() -> None:
    threading.Thread(target=_worker, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), _Handler)
    log.info("fb_bell receiver on http://%s:%d/fb", HOST, PORT)
    srv.serve_forever()


def stats() -> None:
    lines = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines() if LOG_FILE.exists() else []
    c: dict[str, int] = {}
    for ln in lines:
        for k in ("heartbeat reloaded", "heartbeat user_on_tab", "heartbeat night", "entry via=load",
                  "entry via=live", "fresh=True", "lead=False", "BLOCKED", "ingest pass", "ingest duplicate", "ingest gate_", "ingest scored"):
            if k in ln:
                c[k] = c.get(k, 0) + 1
    print(json.dumps(c, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)   # its INFO lines carry API keys in URLs
    if "--stats" in sys.argv:
        stats()
    else:
        serve()
