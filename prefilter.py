"""Keyword pre-gate: cheap regex classifier so obvious noise never reaches the
LLM (or the user's tables while no LLM is configured).

classify() returns a reason string:
  pass             -> becomes a candidate (scored when an LLM is configured)
  partnership      -> equity/co-founder ask: kept in a low-priority bucket
  question         -> (QUESTION_ROOTS only) a domain question Or could answer
                      and convert; scored separately by scorer.score_question
  gate_seeker      -> a job-SEEKER post (someone offering themselves)
  gate_community   -> unpaid volunteer / data-collection / survey ask
  gate_noise       -> admin/welcome post, course/workshop/event ad
  gate_promo       -> a product launch / beta / "we built" showcase
  gate_full_time   -> full-time-only role, no freelance/contract signal
  gate_location    -> locked to another country/region (US-only, etc.); the
                      engineer is in Israel (remote or IL only)
  gate_spam        -> design/typing/marketing gig with no strong domain term
  gate_offtopic    -> fails the domain/intent keyword requirements
  gate_closed      -> the posting says it stopped accepting applications
  gate_paywall     -> a board that makes Or pay to register (X-Place)
  gate_ai_training -> a reposted AI-training talent pool (Mercor, micro1...)
  gate_stale       -> older than MAX_LEAD_AGE_DAYS; almost certainly filled
  gate_lowbudget   -> stated budget (converted to USD) is below the floor

Order matters: identity of the POSTER (seeker) and the ASK (community/noise)
trump everything; then engagement model (FT/partnership); then topic.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

import budget
import config
from models import Lead


def _too_old(lead: Lead) -> bool:
    """True when the gig is old enough that it is almost certainly filled.

    Uses the fetcher's post date when there is one, and otherwise falls back to
    a date written in the post body - Facebook supplies no date at all, so a
    2-year-old post looked as fresh as today's until this existed.
    """
    cutoff_days = config.MAX_LEAD_AGE_DAYS
    now = datetime.now(timezone.utc)
    if lead.posted_at:
        posted = lead.posted_at
        if posted.tzinfo is None:
            posted = posted.replace(tzinfo=timezone.utc)
        if (now - posted).days > cutoff_days:
            return True
    # Facebook renders an explicit year only on OLD posts ("March 31, 2024");
    # fresh ones show "2h" or "June 18", so a match here is already suspicious.
    m = config.STALE_DATE_RE.search("\n".join(lead.raw_text.splitlines()[:6]))
    if m:
        stamp = f"{m.group(1)} {m.group(2)} {m.group(3)}"
        # %b for "Mar", %B for "March". Trying only %B silently swallowed every
        # abbreviated date - which is exactly the form search-index results use.
        for fmt in ("%b %d %Y", "%B %d %Y"):
            try:
                when = datetime.strptime(stamp, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if (now - when).days > cutoff_days:
                return True
            break
    return False


def classify(lead: Lead) -> str:
    src_root = lead.source.split("/")[0]
    text = lead.raw_text
    if not text or len(text) < 25:
        return "gate_offtopic"

    # Closed/expired beats everything, including the bypass sources: a filled
    # gig is worth nothing no matter how well it matches.
    if "[CLOSED" in text[:120]:
        return "gate_closed"
    # boards that charge Or to register before he can bid (X-Place, 2026-11-05):
    # a lead there costs money to act on, also when reshared in a group
    if src_root in config.PAID_BOARD_SOURCES or config.PAID_BOARD_RE.search(
            f"{lead.url} {text}"):
        return "gate_paywall"
    # an AI-training talent pool reposted by a referral hunter: Or applies to
    # the pool once, so 48 reposts in 30 days were noise (2026-11-08)
    if src_root not in config.AI_TRAINING_SOURCES_OK and config.AI_TRAINING_RE.search(text):
        return "gate_ai_training"
    if _too_old(lead):
        return "gate_stale"

    if src_root in config.GATE_BYPASS_SOURCES:
        return "pass"

    if config.SEEKER_RE.search(text):
        return "gate_seeker"
    if config.COMMUNITY_RE.search(text):
        return "gate_community"
    if config.NOISE_RE.search(config.NEGATED_NOISE_RE.sub(" ", text)):
        return "gate_noise"
    # a product launch / showcase, unless it also asks for a person or names money
    if config.PROMO_RE.search(text) and not config.CLIENT_ASK_RE.search(text) \
            and not config.PROMO_PAY_RE.search(text):
        return "gate_promo"

    # Locked to another country/region with no Israel/worldwide/remote-anywhere
    # option -> the engineer (Israel-based) can't take it.
    if config.LOCATION_BLOCK_RE.search(text) and not config.LOCATION_OK_RE.search(text):
        return "gate_location"

    # user rule: 35-40+ hrs/wk is full-time in practice, whatever the label says
    # (Braintrust-style listings carry "Hours/wk: 40" on 'freelance' contracts)
    m = re.search(r"Hours/wk:\s*(\d+)", text)
    if m and int(m.group(1)) >= 35:
        return "gate_full_time"
    # the board's structured job-type field says full-time: trust it over
    # flexible-sounding words in the description
    if config.FT_FIELD_RE.search(text):
        return "gate_full_time"

    has_flex = bool(config.FLEX_RE.search(text))
    if not has_flex:
        # explicit FT marker, or a career-board source that is FT by default
        if config.FT_RE.search(text) or src_root in config.FT_DEFAULT_SOURCES:
            return "gate_full_time"
        if src_root == "whatsapp" and config.WA_JOB_CARD_RE.search(text):
            return "gate_full_time"
        # a salaried job-ad template (about us / responsibilities / benefits /
        # company size / salary) that never says "full-time" - 2026-11-05
        if config.employee_ad_hits(text) >= config.EMPLOYEE_AD_MIN:
            return "gate_full_time"

    if config.PARTNER_RE.search(text) and not config.BUDGET_SIGNAL_RE.search(
            config.NO_BUDGET_RE.sub(" ", text)):
        return "partnership"

    # Pays too little to be worth the engineer's time. Runs after the identity
    # and engagement gates so the reason recorded is the most informative one.
    low, _why = budget.too_low(text)
    if low:
        return "gate_lowbudget"

    # Spam kill: pure design/typing/marketing gigs that only matched via a weak
    # "AI ..." tag. A STRONG domain term (CV/OCR/ML/algorithm/...) rescues them.
    if config.SPAM_RE.search(text) and not config.STRONG_DOMAIN_RE.search(text):
        return "gate_spam"

    # On broad job boards every listing is an "engagement" match by definition,
    # so require actual domain relevance - same for HN threads.
    if src_root in config.STRONG_DOMAIN_SOURCES:
        # header only (title / types / tags): the description's company blurb
        # ("we use machine learning") matched 785 of 880 such listings
        header = text.split("\n\n", 1)[0]
        return "pass" if config.STRONG_DOMAIN_RE.search(header) else "gate_offtopic"
    if lead.source.startswith("hn/") or src_root in config.DOMAIN_REQUIRED_SOURCES:
        return "pass" if config.DOMAIN_RE.search(text) else "gate_offtopic"
    # Discussion-heavy communities: every post matches DOMAIN, so require
    # hiring intent (ENGAGE) as well.
    if lead.source in config.INTENT_REQUIRED_SOURCES or src_root in config.INTENT_REQUIRED_ROOTS:
        intent_re = (config.HIRE_INTENT_RE if src_root in ("r", "discourse")
                     else config.ENGAGE_RE)
        ok = config.DOMAIN_RE.search(text) and intent_re.search(text)
        if ok:
            return "pass"
        # Not a job, but maybe a domain question Or can answer and convert.
        # (URLs stripped first: '?utm_source=' in a job-board link is not a question)
        prose = re.sub(r"\S+://\S+", " ", text)
        if (src_root in config.QUESTION_ROOTS and config.STRONG_DOMAIN_RE.search(prose)
                and config.QUESTION_RE.search(prose) and not config.LEARNER_RE.search(prose)
                and not config.QUESTION_BLOCK_RE.search(prose)
                and len(prose.strip()) <= config.QUESTION_MAX_CHARS):
            return "question"
        return "gate_offtopic"
    ok = config.DOMAIN_RE.search(text) or config.ENGAGE_RE.search(text)
    return "pass" if ok else "gate_offtopic"


def passes_gate(lead: Lead) -> bool:
    """Back-compat boolean wrapper (partnerships count as not-passing)."""
    return classify(lead) == "pass"
