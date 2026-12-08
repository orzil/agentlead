"""SQLite storage: leads, dedup, processed-email tracking, key/value cursors."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import config
from models import Lead, LeadScore

try:
    from rapidfuzz import fuzz

    def _similarity(a: str, b: str, cutoff: float = 0) -> float:
        # below the cutoff rapidfuzz returns 0 early - same verdict, less work
        return fuzz.token_set_ratio(a, b, score_cutoff=cutoff)
except ImportError:  # graceful fallback, no hard dependency
    from difflib import SequenceMatcher

    def _similarity(a: str, b: str, cutoff: float = 0) -> float:
        return SequenceMatcher(None, a, b).ratio() * 100


SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY,
    url_hash TEXT UNIQUE NOT NULL,
    url TEXT NOT NULL,
    source TEXT NOT NULL,
    author TEXT,
    lang TEXT,
    posted_at TEXT,
    fetched_at TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',  -- new|duplicate|gated_out|scored|notified|digest_pending|digested|error
    score INTEGER,
    category TEXT,
    work_type TEXT,
    summary TEXT,
    budget TEXT,
    red_flags TEXT,
    reasoning TEXT,
    extra_urls TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_leads_fetched ON leads(fetched_at);
CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);

CREATE TABLE IF NOT EXISTS seen_emails (
    message_id TEXT PRIMARY KEY,
    seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS replies (
    id INTEGER PRIMARY KEY,
    lead_id INTEGER UNIQUE NOT NULL REFERENCES leads(id),
    channel TEXT NOT NULL,            -- reddit | freelancer
    message TEXT NOT NULL,
    meta TEXT DEFAULT '{}',           -- channel-specific: bid amount/period, dm/comment...
    status TEXT NOT NULL DEFAULT 'pending',  -- pending|approved|sent|failed|skipped
    error TEXT,
    created_at TEXT NOT NULL,
    sent_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_replies_status ON replies(status);

-- WhatsApp groups are NOT leads: this is a discovery list of invite links for
-- the user to join BY HAND (the account is never automated). Populated by
-- discover_whatsapp_groups.py from stored post text + public search.
CREATE TABLE IF NOT EXISTS whatsapp_groups (
    code TEXT PRIMARY KEY,            -- invite code from chat.whatsapp.com/<code>
    url TEXT NOT NULL,
    name TEXT,                        -- og:title when the invite is live
    status TEXT NOT NULL DEFAULT 'pending',  -- pending|live|revoked|unknown
    relevance INTEGER DEFAULT 0,      -- keyword hits in the group name
    region TEXT,                      -- IL (Hebrew name) | GLOBAL
    found_via TEXT,                   -- leads_db | reddit_search | ddg
    first_seen TEXT NOT NULL,
    last_checked TEXT,
    joined INTEGER DEFAULT 0,
    notified INTEGER DEFAULT 0        -- per-row, NOT a global cursor: a group can be
                                      -- found today and validated days later once it
                                      -- clears the per-run validation cap
);
CREATE INDEX IF NOT EXISTS idx_wa_status ON whatsapp_groups(status);

-- Facebook groups DISCOVERED by discover_fb_groups.py (distinct from the curated
-- config.FACEBOOK_GROUPS list the scraper reads). Public ones graduate into that
-- config; private ones become a join list for the user - the agent never sends a
-- join request, because automating the user's FB account risks a ban.
CREATE TABLE IF NOT EXISTS facebook_groups (
    slug TEXT PRIMARY KEY,            -- facebook.com/groups/<slug>
    url TEXT NOT NULL,
    name TEXT,                        -- og:title / page title once probed
    status TEXT NOT NULL DEFAULT 'pending',  -- pending|public|private|gone|unknown
    relevance INTEGER DEFAULT 0,      -- keyword hits in the group name
    region TEXT,                      -- IL (Hebrew name) | GLOBAL
    found_via TEXT,                   -- leads_db | ddg | gmail | config
    first_seen TEXT NOT NULL,
    last_checked TEXT,
    in_config INTEGER DEFAULT 0,      -- already in config.FACEBOOK_GROUPS
    joined INTEGER DEFAULT 0,         -- user joined it (private ones)
    notified INTEGER DEFAULT 0,       -- per-row, same reasoning as whatsapp_groups
    activity TEXT,                    -- "posts=N recent=N members=N" from the probe
    in_rotation INTEGER DEFAULT 0,    -- promoted: the scraper reads it like a config group
    posts_seen INTEGER DEFAULT 0,     -- smoke-scrape totals, used to demote dead groups
    gate_passed INTEGER DEFAULT 0,
    scrapes INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_fb_status ON facebook_groups(status);

-- Which Telegram message announced which lead, so a one-word REPLY on the phone
-- ("fulltime", "old", "good") can be mapped back to the lead it judges. Without
-- this, Or's verdicts - the best training signal the system has - are lost.
CREATE TABLE IF NOT EXISTS lead_messages (
    message_id INTEGER PRIMARY KEY,
    lead_id INTEGER NOT NULL REFERENCES leads(id),
    sent_at TEXT NOT NULL
);

-- Outbound prospects: companies whose FULL-TIME CV/ML post the gate rejected.
-- They have the need and budget but are hiring an employee; Or pitches contract
-- capacity instead. One row per source lead; Or's follow-up state lives here.
CREATE TABLE IF NOT EXISTS prospects (
    lead_id INTEGER PRIMARY KEY REFERENCES leads(id),
    status TEXT NOT NULL DEFAULT 'pending',   -- pending|sent_to_user|contacted|replied|won|skip
    draft TEXT,
    created_at TEXT NOT NULL,
    surfaced_at TEXT
);
"""

# Columns added after a table first shipped. ALTER TABLE ADD COLUMN is cheap and
# idempotent here (sqlite has no ADD COLUMN IF NOT EXISTS), so just try each one.
_MIGRATIONS = [
    ("whatsapp_groups", "notified", "INTEGER DEFAULT 0"),
    # The cloud carries leads.db forward in the Actions cache, so a table that
    # already exists there never picks up a new column from SCHEMA - it has to
    # come through here. Skipping this broke a cloud probe run with
    # "no such column: activity" while the local DB was fine.
    ("facebook_groups", "activity", "TEXT"),
    # Night hunt (wa_night.py): batched LLM verdict on the group NAME, 0-3.
    ("whatsapp_groups", "llm_relevant", "INTEGER"),
    # Outbound follow-up tracking: when Or said "sent", and how many nudges went out.
    ("prospects", "contacted_at", "TEXT"),
    ("prospects", "reminded", "INTEGER DEFAULT 0"),
    # ❓ question leads: a ready-to-paste answer Or can post (scorer.score_question)
    ("leads", "reply_draft", "TEXT"),
    # Promotion + measured yield, so discovery can feed the scraper on its own.
    ("facebook_groups", "in_rotation", "INTEGER DEFAULT 0"),
    ("facebook_groups", "posts_seen", "INTEGER DEFAULT 0"),
    ("facebook_groups", "gate_passed", "INTEGER DEFAULT 0"),
    ("facebook_groups", "scrapes", "INTEGER DEFAULT 0"),
    # When the push actually landed. With posted_at this gives time-to-phone,
    # the number that decides whether Or beats the competition to a reply.
    ("leads", "notified_at", "TEXT"),
    # One-word verdicts replied from Telegram (see feedback.py).
    ("leads", "verdict", "TEXT"),
    ("leads", "verdict_at", "TEXT"),
    # Phone joiner (wa_phone.py): joined | requested | skipped_spam | failed,
    # when, the exact chat title on the phone (the read allowlist), and the
    # join-sheet title/description it saw (its spam check reads these).
    ("whatsapp_groups", "join_status", "TEXT"),
    ("whatsapp_groups", "joined_at", "TEXT"),
    ("whatsapp_groups", "title_on_phone", "TEXT"),
    ("whatsapp_groups", "priority", "INTEGER"),
    ("whatsapp_groups", "last_read", "TEXT"),
    # Per-group watermark (wa_phone.read_pass): the newest message already
    # ingested. A group whose chat-list row is not newer is never opened, and
    # a read stops scrolling up once it reaches this point.
    ("whatsapp_groups", "last_msg_at", "TEXT"),
    ("whatsapp_groups", "last_msg_key", "TEXT"),
    ("whatsapp_groups", "msgs_seen", "INTEGER DEFAULT 0"),
]


def _migrate(conn: sqlite3.Connection) -> None:
    for table, column, decl in _MIGRATIONS:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
        except sqlite3.OperationalError:
            pass  # already there
    conn.commit()


def connect() -> sqlite3.Connection:
    # 30 s busy wait: the home Reddit trickle and the WhatsApp pass write the
    # same local DB from two processes
    conn = sqlite3.connect(config.DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


_URL_RE = re.compile(r"https?://[^\s?#]+")


def _id_links(text: str) -> set[str]:
    """Links that name ONE posting: a path segment carrying a digit
    (secrethunter.io/jobz/edc067eb26), not a footer like /whatsapp or /upgrade.
    Templated job-board posts score ~100 on token_set_ratio against each other;
    two posts with disjoint id-links are different jobs, whatever the text."""
    out = set()
    for u in _URL_RE.findall(text):
        host, _, path = u.split("://", 1)[1].partition("/")
        if "wa.me" in host:
            continue
        if any(re.search(r"\d", seg) for seg in path.split("/") if seg):
            out.add(u.rstrip("/.,)").lower())
    return out


_WAME_TAIL_RE = re.compile(r"(https://wa\.me/\d{8,15})\s*$")


def insert_lead(conn: sqlite3.Connection, lead: Lead) -> int | None:
    """Insert a lead. Returns row id, or None if duplicate (by URL or fuzzy text)."""
    h = url_hash(lead.url)
    exists = conn.execute("SELECT id FROM leads WHERE url_hash=?", (h,)).fetchone()
    if exists:
        return None

    # Reddit cross-posts: the same [Hiring] title in r/computervision, r/techjobs
    # and r/MLjobs was pushed 3x on 2026-11-04 - the fuzzy pass below only sees
    # the newest 400 rows (~4h at ~2,300 rows/day) and one copy was title-only.
    # An exact title match over 7 days, done inside SQLite, catches them all.
    title = lead.raw_text.split("\n", 1)[0].strip()
    if lead.source.startswith("r/") and len(title) >= 30:
        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        prefix = title + "\n"
        row = conn.execute(
            "SELECT id FROM leads WHERE fetched_at > ? AND source LIKE 'r/%'"
            # a title-only copy is stored stripped, with no "\n" after the title:
            # 2026-12-07 a $120-150/hr contract was pushed from r/forhire and
            # again from r/search because only the prefix form was compared
            " AND (substr(raw_text, 1, ?) = ? OR trim(raw_text) = ?) LIMIT 1",
            (week_ago, len(prefix), prefix, title)).fetchone()
        if row:
            conn.execute("UPDATE leads SET extra_urls = extra_urls || ' ' || ? WHERE id=?",
                         (lead.url, row["id"]))
            conn.commit()
            return None

    # Fuzzy dedup against the last 7 days (cross-posted FB group posts etc.)
    text = lead.raw_text[:1500]
    if len(text) > 60:  # too-short texts fuzz-match everything
        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        # only the compared prefix leaves SQLite (rows average ~2.3 KB)
        recent = conn.execute(
            "SELECT id, substr(raw_text, 1, 1500) AS head FROM leads"
            " WHERE fetched_at > ? ORDER BY id DESC LIMIT 400",
            (week_ago,),
        ).fetchall()
        own_ids = _id_links(text)
        for row in recent:
            if _similarity(text, row["head"], config.DEDUP_SIMILARITY) >= config.DEDUP_SIMILARITY:
                other_ids = _id_links(row["head"])
                if own_ids and other_ids and not (own_ids & other_ids):
                    continue    # same template, different job (WhatsApp job-board bots)
                conn.execute(
                    "UPDATE leads SET extra_urls = extra_urls || ' ' || ? WHERE id=?",
                    (lead.url, row["id"]),
                )
                # The WhatsApp notification copy usually lands first and has no
                # number; the screen-read copy that follows ends in a wa.me line.
                # Keep the number instead of dropping it with the duplicate.
                m = _WAME_TAIL_RE.search(lead.raw_text)
                if m:
                    conn.execute(
                        "UPDATE leads SET raw_text = raw_text || ? WHERE id=?"
                        " AND raw_text NOT LIKE '%https://wa.me/%'",
                        ("\n\n" + m.group(1), row["id"]))
                conn.commit()
                return None

    cur = conn.execute(
        """INSERT INTO leads (url_hash, url, source, author, lang, posted_at, fetched_at, raw_text)
           VALUES (?,?,?,?,?,?,?,?)""",
        (
            h, lead.url, lead.source, lead.author, lead.lang,
            lead.posted_at.isoformat() if lead.posted_at else None,
            datetime.now(timezone.utc).isoformat(),
            lead.raw_text,
        ),
    )
    conn.commit()
    return cur.lastrowid


def link_message(conn: sqlite3.Connection, message_id: int, lead_id: int) -> None:
    """Remember which Telegram message announced this lead."""
    conn.execute(
        "INSERT OR REPLACE INTO lead_messages (message_id, lead_id, sent_at)"
        " VALUES (?,?,?)",
        (message_id, lead_id, datetime.now(timezone.utc).isoformat()))
    conn.commit()


def lead_for_message(conn: sqlite3.Connection, message_id: int) -> int | None:
    row = conn.execute("SELECT lead_id FROM lead_messages WHERE message_id=?",
                       (message_id,)).fetchone()
    return row["lead_id"] if row else None


def set_status(conn: sqlite3.Connection, lead_id: int, status: str) -> None:
    conn.execute("UPDATE leads SET status=? WHERE id=?", (status, lead_id))
    conn.commit()


def save_score(conn: sqlite3.Connection, lead_id: int, s: LeadScore, status: str) -> None:
    conn.execute(
        """UPDATE leads SET score=?, category=?, work_type=?, summary=?, budget=?,
           red_flags=?, reasoning=?, status=? WHERE id=?""",
        (
            s.score, s.category, s.work_type, s.summary, s.budget_mentioned,
            json.dumps(s.red_flags, ensure_ascii=False), s.reasoning, status, lead_id,
        ),
    )
    conn.commit()


def digest_pending(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM leads WHERE status='digest_pending' ORDER BY score DESC"
    ).fetchall()


def email_seen(conn: sqlite3.Connection, message_id: str) -> bool:
    return bool(
        conn.execute("SELECT 1 FROM seen_emails WHERE message_id=?", (message_id,)).fetchone()
    )


def mark_email_seen(conn: sqlite3.Connection, message_id: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO seen_emails (message_id, seen_at) VALUES (?,?)",
        (message_id, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()


def queue_reply(conn: sqlite3.Connection, lead_id: int, channel: str,
                message: str, meta: dict) -> int | None:
    """Queue a reply draft. Returns row id, or None if this lead already has one."""
    try:
        cur = conn.execute(
            "INSERT INTO replies (lead_id, channel, message, meta, created_at) "
            "VALUES (?,?,?,?,?)",
            (lead_id, channel, message, json.dumps(meta, ensure_ascii=False),
             datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:  # one reply per lead, ever
        return None


def replies_by_status(conn: sqlite3.Connection, status: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT r.*, l.source, l.url, l.score, l.summary FROM replies r "
        "JOIN leads l ON l.id = r.lead_id WHERE r.status=? ORDER BY r.id",
        (status,),
    ).fetchall()


def set_reply_status(conn: sqlite3.Connection, reply_id: int, status: str,
                     error: str | None = None) -> None:
    conn.execute(
        "UPDATE replies SET status=?, error=?, "
        "sent_at=CASE WHEN ?='sent' THEN ? ELSE sent_at END WHERE id=?",
        (status, error, status, datetime.now(timezone.utc).isoformat(), reply_id),
    )
    conn.commit()


def replies_sent_today(conn: sqlite3.Connection) -> int:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    row = conn.execute(
        "SELECT COUNT(*) c FROM replies WHERE status='sent' AND sent_at >= ?",
        (today,),
    ).fetchone()
    return row["c"]


def kv_get(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def kv_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO kv (key, value) VALUES (?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    conn.commit()
