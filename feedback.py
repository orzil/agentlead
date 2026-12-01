"""Turn Or's one-word Telegram replies into permanent training signal.

Every accuracy fix in this project so far started with him spotting a bad lead
and explaining it in chat: a full-time role scored 7, an expired listing, a
seeker self-promo, a $30 budget. Each was a real gate gap - and each judgement
was then thrown away, so nothing stopped the same class of mistake returning.

This closes that loop with the smallest possible interface. He replies to the
lead's Telegram message with ONE WORD. The verdict is recorded against the lead,
appended to eval_cases.json (the regression set), and - for the negative
verdicts - names the gate that should have caught it, so tuning has a target.

Nothing here sends messages or changes leads he did not judge.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone

import config
import db

log = logging.getLogger("feedback")

EVAL_FILE = config.BASE_DIR / "eval_cases.json"

# verdict -> (what it means for the lead, which gate SHOULD have caught it)
VERDICTS = {
    "good":     ("keep", None),
    "applied":  ("handled", None),
    "fulltime": ("bad", "gate_full_time"),
    "old":      ("bad", "gate_stale"),
    "expired":  ("bad", "gate_stale"),
    "closed":   ("bad", "gate_closed"),
    "spam":     ("bad", "gate_spam"),
    "seeker":   ("bad", "gate_seeker"),
    "promo":    ("bad", "gate_promo"),
    "lowpay":   ("bad", "gate_lowbudget"),
    "crowded":  ("bad", "gate_crowded"),
    "offtopic": ("bad", "gate_offtopic"),
}
# Outbound prospects (outbound.py): Or logs what happened after he messaged a company.
PROSPECT_WORDS = {"sent": "contacted", "contacted": "contacted", "replied": "replied",
                  "won": "won", "skip": "skip"}
# volume controls - Or tunes the push threshold himself rather than asking
TUNING = {"less": +1, "more": -1}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _append_eval_case(lead_row, verdict: str, expected_gate: str | None) -> None:
    """Grow the regression set. Positive cases matter as much as negative ones:
    a gate that rejects everything scores 100% on rejections alone."""
    cases = []
    if EVAL_FILE.exists():
        try:
            cases = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            cases = []
    # A later verdict REPLACES an earlier one rather than being ignored: Or
    # changing his mind about a lead is information, and silently keeping the
    # first answer would bake a wrong label into the regression set forever.
    cases = [c for c in cases if c.get("url") != lead_row["url"]]
    cases.append({
        "url": lead_row["url"],
        "source": lead_row["source"],
        "text": (lead_row["raw_text"] or "")[:1200],
        "posted_at": lead_row["posted_at"],
        "verdict": verdict,
        "expect": expected_gate or "pass",
        "scored": lead_row["score"],
        "added": _now(),
    })
    EVAL_FILE.write_text(json.dumps(cases, ensure_ascii=False, indent=1),
                         encoding="utf-8")


def _apply(conn, lead_id: int, word: str) -> str:
    row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    if row is None:
        return "lead gone"
    action, expected_gate = VERDICTS[word]
    conn.execute("UPDATE leads SET verdict=?, verdict_at=? WHERE id=?",
                 (word, _now(), lead_id))
    if action == "bad":
        conn.execute("UPDATE leads SET status='gated_out', reasoning=? WHERE id=?",
                     (f"user verdict: {word} (should have been {expected_gate})", lead_id))
    elif action == "handled":
        conn.execute("UPDATE leads SET status='handled' WHERE id=?", (lead_id,))
    # "good" deliberately changes no status - it is a positive label, not an action
    conn.commit()
    _append_eval_case(row, word, expected_gate)
    return f"lead {lead_id} marked {word}"


def _tg(method: str, **body) -> None:
    import httpx
    try:
        httpx.post(f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{method}",
                   json=body, timeout=15)
    except Exception as e:
        log.info("telegram %s failed: %s", method, str(e)[:90])


def _on_button(conn, cq: dict) -> str | None:
    """A tap on a verdict button under a push: "v:<word>:<url_hash prefix>".
    Answers the tap and leaves only the chosen verdict under the message."""
    data = cq.get("data") or ""
    parts = data.split(":")
    word = parts[1] if len(parts) == 3 and parts[0] == "v" else ""
    note = "?"
    if word in VERDICTS and re.fullmatch(r"[0-9a-f]{8,64}", parts[2]):
        row = conn.execute("SELECT id FROM leads WHERE url_hash LIKE ? LIMIT 1",
                           (parts[2] + "%",)).fetchone()
        if row:
            log.info("%s", _apply(conn, row["id"], word))
            note = f"marked {word}"
        else:
            note = "lead not in this DB yet - try again after the next sync"
            word = ""
    _tg("answerCallbackQuery", callback_query_id=cq.get("id"), text=note)
    msg = cq.get("message") or {}
    if word and msg.get("message_id"):
        _tg("editMessageReplyMarkup", chat_id=msg.get("chat", {}).get("id"),
            message_id=msg["message_id"],
            reply_markup={"inline_keyboard": [[{"text": f"✓ {word}", "callback_data": data}]]})
    return word or None


def poll(conn) -> dict:
    """Read replies and button taps since the last offset and act on them.

    Runs in the HOME loop (reddit_loop.pyw). Telegram hands each update to one
    poller only, and until 2026-12-01 that was the cloud pass, whose DB does not
    know the messages the home machine pushed (WhatsApp, Reddit, the Facebook
    bell) - every verdict Or sent was consumed there and dropped. leadagent.yml
    now skips this job while the home heartbeat is fresh."""
    import httpx

    if not config.TELEGRAM_BOT_TOKEN:
        return {}
    offset = int(db.kv_get(conn, "tg_update_offset", "0") or 0)
    try:
        r = httpx.get(
            f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/getUpdates",
            params={"offset": offset + 1, "timeout": 0,
                    "allowed_updates": '["message","callback_query"]'},
            timeout=25)
        r.raise_for_status()
        updates = r.json().get("result", [])
    except Exception as e:
        log.info("feedback poll failed: %s", str(e)[:90])
        return {}

    counts: dict[str, int] = {}
    for u in updates:
        offset = max(offset, u.get("update_id", 0))
        if u.get("callback_query"):
            word = _on_button(conn, u["callback_query"])
            if word:
                counts[word] = counts.get(word, 0) + 1
            continue
        msg = u.get("message") or {}
        word = (msg.get("text") or "").strip().lower().split()[:1]
        word = word[0] if word else ""
        if word in TUNING:
            new = max(1, min(10, config.PUSH_THRESHOLD + TUNING[word]))
            db.kv_set(conn, "push_threshold_override", str(new))
            counts[f"threshold->{new}"] = counts.get(f"threshold->{new}", 0) + 1
            log.info("push threshold retuned to %d by '%s'", new, word)
            continue
        if word in PROSPECT_WORDS:
            target = (msg.get("reply_to_message") or {}).get("message_id")
            lead_id = db.lead_for_message(conn, target) if target else None
            if lead_id:
                import outbound
                if outbound.mark(conn, lead_id, PROSPECT_WORDS[word]):
                    log.info("prospect %s marked %s", lead_id, PROSPECT_WORDS[word])
                    counts[word] = counts.get(word, 0) + 1
            continue
        if word not in VERDICTS:
            continue
        replied_to = (msg.get("reply_to_message") or {}).get("message_id")
        if not replied_to:
            continue          # a bare word with no reply target judges nothing
        lead_id = db.lead_for_message(conn, replied_to)
        if not lead_id:
            continue
        log.info("%s", _apply(conn, lead_id, word))
        counts[word] = counts.get(word, 0) + 1
    db.kv_set(conn, "tg_update_offset", str(offset))
    if counts:
        log.info("feedback: %s", counts)
    return counts
