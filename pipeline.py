"""The processing pipeline every fetched post goes through:

    dedup (URL + fuzzy text)  ->  keyword gate  ->  LLM score  ->  route
"""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone

import config
import db
import freshness
import notifier
import prefilter
import scorer
from models import Lead

log = logging.getLogger("pipeline")


def ingest(conn: sqlite3.Connection, lead: Lead) -> str:
    """Process one lead end-to-end. Returns final status string."""
    if not lead.url or not lead.raw_text:
        return "skipped_empty"

    lead_id = db.insert_lead(conn, lead)
    if lead_id is None:
        return "duplicate"
    return process(conn, lead_id, lead)


def process(conn: sqlite3.Connection, lead_id: int, lead: Lead) -> str:
    """Gate, score and route a lead already stored as `lead_id`. Split out of
    ingest() so a stored lead can be re-run when fuller text arrives (the Facebook
    feed reader finding the whole post behind a 50-char bell snippet)."""
    verdict = prefilter.classify(lead)
    if verdict == "partnership":
        # equity/co-founder asks: low-priority bucket, no scoring, no pushes
        conn.execute("UPDATE leads SET status='partnership', reasoning='gate: partnership' "
                     "WHERE id=?", (lead_id,))
        conn.commit()
        return "partnership"
    if verdict == "question":
        return _route_question(conn, lead_id, lead)
    if verdict != "pass":
        # keep the gate reason in `reasoning` for tuning (e.g. 'gate: full_time')
        conn.execute("UPDATE leads SET status='gated_out', reasoning=? WHERE id=?",
                     (f"gate: {verdict.removeprefix('gate_')}", lead_id))
        conn.commit()
        if verdict == "gate_full_time" and config.OUTBOUND_FULLTIME:
            try:   # a company hiring full-time for Or's niche is an outbound prospect
                import outbound
                outbound.capture(conn, lead_id, lead.raw_text)
            except Exception as e:
                log.error("outbound capture failed for lead %s: %s", lead_id, e)
        return verdict  # per-reason stats, e.g. gate_full_time

    try:
        score = scorer.score_lead(lead)
    except Exception as e:
        log.error("scoring failed for lead %s: %s", lead_id, e)
        db.set_status(conn, lead_id, "error")
        return "error"

    if score is None:  # no LLM backend configured -> store for later
        db.set_status(conn, lead_id, "scored")
        return "stored_unscored"

    # Age is applied here, not in the rubric: the model rarely knows the date
    # because posts seldom state it, while the fetcher always does. A month-old
    # gig is usually filled and must not sit at the top of the table.
    score, _days = freshness.apply(score, lead.posted_at, lead.raw_text)

    # Or can retune this from his phone with "less"/"more" - read it per lead so
    # the change takes effect immediately, not at the next restart.
    push_at = int(db.kv_get(conn, "push_threshold_override", "") or config.PUSH_THRESHOLD)
    if _days is not None and _days > config.PUSH_MAX_AGE_DAYS:
        db.save_score(conn, lead_id, score, "scored")      # too old to be worth a ping
        return "scored_stale"
    if score.score >= push_at:
        db.save_score(conn, lead_id, score, "scored")
        row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        pitch = scorer.draft_pitch(lead) if config.PITCH_DRAFTS else None
        msg_id = notifier.notify_lead(row, pitch=pitch)
        if msg_id:
            # stamp the push time (time-to-phone) and remember which Telegram
            # message this lead is, so a one-word reply can be mapped back to it
            conn.execute("UPDATE leads SET notified_at=? WHERE id=?",
                         (datetime.now(timezone.utc).isoformat(), lead_id))
            db.link_message(conn, msg_id, lead_id)
        db.set_status(conn, lead_id, "notified" if msg_id else "scored")
        if score.score >= config.REPLY_MIN_SCORE:
            try:
                import replier
                replier.consider(conn, lead_id)
            except Exception as e:
                log.error("replier failed for lead %s: %s", lead_id, e)
        return "notified"

    if score.score >= min(config.DIGEST_THRESHOLD, push_at):
        db.save_score(conn, lead_id, score, "digest_pending")
        return "digest_pending"

    db.save_score(conn, lead_id, score, "scored")
    return "scored_low"


def _route_question(conn: sqlite3.Connection, lead_id: int, lead: Lead) -> str:
    """A domain question from group chat: its own small prompt, its own push.
    Uses the same push threshold (and so the same less/more tuning) as jobs."""
    try:
        q = scorer.score_question(lead)
    except Exception as e:
        log.error("question scoring failed for lead %s: %s", lead_id, e)
        q = None
    if q is None:
        db.set_status(conn, lead_id, "question")     # unscored; kept for review
        return "question_unscored"
    push_at = int(db.kv_get(conn, "push_threshold_override", "") or config.PUSH_THRESHOLD)
    status = "question_low"
    conn.execute("UPDATE leads SET score=?, category='question', work_type='unclear', "
                 "summary=?, reasoning=?, reply_draft=? WHERE id=?",
                 (q["score"], q["why"], q["angle"], q.get("reply") or None, lead_id))
    if config.QUESTION_PUSH and q["score"] >= push_at:
        row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        msg_id = notifier.notify_question(row)
        if msg_id:
            conn.execute("UPDATE leads SET notified_at=? WHERE id=?",
                         (datetime.now(timezone.utc).isoformat(), lead_id))
            db.link_message(conn, msg_id, lead_id)
            status = "question_notified"
    conn.execute("UPDATE leads SET status=? WHERE id=?", (status, lead_id))
    conn.commit()
    return status


def ingest_many(conn: sqlite3.Connection, leads: list[Lead], job: str) -> dict[str, int]:
    stats: dict[str, int] = {}
    for lead in leads:
        try:
            status = ingest(conn, lead)
        except Exception as e:
            log.exception("ingest failed in %s: %s", job, e)
            status = "error"
        stats[status] = stats.get(status, 0) + 1
    if stats:
        log.info("[%s] %s", job, stats)
    return stats
