"""Configuration: loads .env, defines keywords and source settings.

Everything in this project is free-tier only:
  - LLM scoring:  Google Gemini free tier (or local Ollama)
  - Notifications: Telegram bot API
  - Reddit:        official API free tier
  - HN:            Algolia public API
  - Facebook/Upwork/Wellfound: email alerts parsed over Gmail IMAP
  - Secret Tel Aviv: public endpoint (X-Place removed 2026-11-05: paid registration)
"""
from __future__ import annotations

import os
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "leads.db"
LOG_PATH = BASE_DIR / "agent.log"


def _load_env(path: Path) -> None:
    """Minimal .env loader (no dependency). Lines: KEY=VALUE, # comments."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_env(BASE_DIR / ".env")


def env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


# --- Telegram ---------------------------------------------------------------
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = env("TELEGRAM_CHAT_ID")

# --- LLM backend ------------------------------------------------------------
# "gemini" (free API key from https://aistudio.google.com) | "ollama" | "none"
LLM_BACKEND = env("LLM_BACKEND", "gemini").lower()
GEMINI_API_KEY = env("GEMINI_API_KEY")
# Tried in order; first one available on the account wins.
GEMINI_MODEL_PREFERENCE = [
    m.strip()
    for m in env(
        "GEMINI_MODELS",
        # gemini-2.5-flash removed 2026-08-06: "no longer available to new users".
        # The *-latest aliases point at preview models whose free-tier daily
        # request budget is tiny, so the stable 2.0 models come first.
        "gemini-2.0-flash,gemini-2.0-flash-lite,gemini-flash-latest,gemini-3-flash",
    ).split(",")
    if m.strip()
]
OLLAMA_URL = env("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = env("OLLAMA_MODEL", "qwen2.5:7b")
# Ollama's default window is 4096 tokens and it cuts silently: the scoring rubric
# is ~1,650 tokens, so a 6,000-char Hebrew post got only 2,050 of its 4,174 tokens
# read (measured 2026-12-13). One value for every call also stops Ollama reloading
# the model when wa_night (8192) and the scorer alternate.
OLLAMA_NUM_CTX = int(env("OLLAMA_NUM_CTX", "8192"))
# Hybrid scoring: use Gemini while its (small) free daily quota lasts, then fall
# back to local Ollama, which has no quota at all. Gemini gives the better
# judgement; Ollama gives unlimited volume - together they clear a backlog that
# neither could alone. No-ops harmlessly where Ollama isn't installed (e.g. the
# GitHub Actions runner), because the fallback swallows connection errors.
LLM_FALLBACK_OLLAMA = env("LLM_FALLBACK_OLLAMA", "1") in ("1", "true", "yes")
# Spend the ~20 free Gemini calls/day on PITCHES, not scoring. Scoring runs on
# hundreds of leads and Ollama handles structured classification well; a pitch
# is written for the two or three leads that reach the push threshold and is
# the one thing Or actually pastes to a client, so it gets the better model.
GEMINI_RESERVE_FOR_PITCH = env("GEMINI_RESERVE_FOR_PITCH", "1") in ("1", "true", "yes")

# --- Extra free LLM providers -------------------------------------------------
# Gemini's free tier is ~20 calls/day, which is not enough on its own. Probed
# 2026-08-10: Groq, Cerebras, OpenRouter, Mistral, Together and HuggingFace are
# ALL OpenAI-compatible, so one adapter reaches every one of them and the chain
# simply moves on when a provider's quota runs out.
#
# Order is deliberate - quality first, since these are used for the PITCH (the
# text Or actually sends someone) and for scoring only when Ollama is down:
#   openrouter : free tier includes several strong models, no card required.
#   groq       : smaller models but very fast and a generous daily allowance.
#   cerebras   : same idea, another independent quota.
# Each entry activates only when its key is present, so an unconfigured provider
# costs nothing and is skipped silently.
LLM_PROVIDERS = [
    {
        "name": "openrouter",
        "base": "https://openrouter.ai/api/v1",
        "key": env("OPENROUTER_API_KEY"),
        # nemotron-3-super, NOT the bigger ultra-550b: tested on real leads
        # 2026-08-10, ultra returned a malformed response and - being a
        # reasoning model - leaks its chain-of-thought as the answer, which is
        # the exact meta-commentary failure the pitch filter exists to catch.
        # super-120b answered a Vietnamese post in Vietnamese, opening on the
        # poster's actual technical obstacle.
        # 2026-10-20: super's only provider (Nvidia) now 404s "Function not
        # found" on every call, so cloud leads that passed the gate were stored
        # UNSCORED and never pushed. minimax-m3.1-flash scored a 3-lead test set
        # right (CV POC 9, full-time 3, Hebrew OCR project 9) with clean JSON;
        # ultra-550b leaked its reasoning again. super stays as the backup.
        # 2026-10-23: minimax-m3.1-flash left the free tier (404) and super still
        # 404s, so the cloud rated nothing and fell back to name keywords.
        # nemotron-3.5-super-vl rated a 6-group test set exactly right. It is a
        # reasoning model: below ~3k max_tokens the answer comes back empty.
        "model": env("OPENROUTER_MODEL", "nvidia/nemotron-3.5-super-vl:free"),
        "min_tokens": 4000,
    },
    {
        "name": "openrouter-backup",
        "base": "https://openrouter.ai/api/v1",
        "key": env("OPENROUTER_API_KEY"),
        "model": env("OPENROUTER_BACKUP_MODEL", "google/gemma-4-31b-it:free"),
    },
    {
        # 2026-10-23: gemma's free endpoint is "rate-limited upstream" most of the
        # day, so a 502 on the primary left nothing to fall back on. lightning
        # rated the 6-group test set within one point. Same key and daily quota:
        # this guards against one model's outage, not against the quota.
        "name": "openrouter-backup2",
        "base": "https://openrouter.ai/api/v1",
        "key": env("OPENROUTER_API_KEY"),
        "model": env("OPENROUTER_BACKUP2_MODEL", "nvidia/nemotron-3.5-lightning:free"),
        "min_tokens": 4000,
    },
    {
        "name": "groq",
        "base": "https://api.groq.com/openai/v1",
        "key": env("GROQ_API_KEY"),
        # 2026-12-09: llama-3.3-70b-versatile left Groq's free plan on 2026-08-16
        # (deprecations page; replacement openai/gpt-oss-120b). Free limits read
        # from the docs that day, PER MODEL: 30 req/min, 1,000 req/day, 8K
        # tokens/min, 200K tokens/day. One scoring call is ~2,700 tokens, so one
        # model covers ~70 leads a day; the two backups below have their own
        # buckets (~220 a day in all; the cloud scores ~50, ~150 with home off).
        # UNTESTED until a key exists: check JSON output and max_tokens on the
        # first real call.
        "model": env("GROQ_MODEL", "openai/gpt-oss-120b"),
        "min_gap": 17,     # 8K tokens/min a model = ~3.5 scoring calls
    },
    {
        "name": "groq-backup",
        "base": "https://api.groq.com/openai/v1",
        "key": env("GROQ_API_KEY"),
        "model": env("GROQ_BACKUP_MODEL", "qwen/qwen3.8-27b"),
        "min_gap": 17,     # 8K tokens/min a model = ~3.5 scoring calls
    },
    {
        "name": "groq-backup2",
        "base": "https://api.groq.com/openai/v1",
        "key": env("GROQ_API_KEY"),
        "model": env("GROQ_BACKUP2_MODEL", "openai/gpt-oss-20b"),
        "min_gap": 17,     # 8K tokens/min a model = ~3.5 scoring calls
    },
    {
        "name": "cerebras",
        "base": "https://api.cerebras.ai/v1",
        "key": env("CEREBRAS_API_KEY"),
        "model": env("CEREBRAS_MODEL", "llama-3.3-70b"),
    },
]


def active_providers() -> list[dict]:
    return [p for p in LLM_PROVIDERS if p.get("key")]

# --- Reddit -----------------------------------------------------------------
REDDIT_CLIENT_ID = env("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = env("REDDIT_CLIENT_SECRET")
REDDIT_USER_AGENT = env("REDDIT_USER_AGENT", "windows:lead-agent:v1.0 (personal lead monitor)")
# Needed only for AUTO-REPLY (posting). Script-app password grant; 2FA must be
# off on the account (or use an app-specific arrangement).
REDDIT_USERNAME = env("REDDIT_USERNAME")
REDDIT_PASSWORD = env("REDDIT_PASSWORD")
# comment | dm. Default changed to COMMENT 2026-08-10.
#
# An unsolicited DM is the fastest way to get reported as spam and lose the
# account, and r/forhire - the highest-volume sub here - explicitly requires
# commenting on the post before DMing. A comment is also public: it is visible
# to everyone else reading the thread, so one reply can bring in more than one
# client. DM stays available for posts that ask for it.
REDDIT_REPLY_VIA = env("REDDIT_REPLY_VIA", "comment")

# Subs that remove or ban unsolicited service offers. Replying here burns the
# account for nothing - the comment is removed before the poster reads it.
REDDIT_NO_REPLY_SUBS = {s.strip().lower() for s in env(
    "REDDIT_NO_REPLY_SUBS",
    "freelance,forhire_meta,jobs,cscareerquestions,learnpython,"
    "machinelearning,datascience,artificial,singularity").split(",") if s.strip()}

# Reddit's own filters silently drop comments from thin accounts, so a reply
# from one is worse than useless: it looks sent, gets removed, and the daily cap
# is spent. Checked once at send time via PRAW.
REDDIT_MIN_KARMA = int(env("REDDIT_MIN_KARMA", "10"))
REDDIT_MIN_ACCOUNT_AGE_DAYS = int(env("REDDIT_MIN_ACCOUNT_AGE_DAYS", "30"))
# Reddit rate-limits new accounts to roughly one comment per 10 minutes.
REDDIT_MIN_SECONDS_BETWEEN_REPLIES = int(env("REDDIT_MIN_SECONDS_BETWEEN_REPLIES", "900"))
SUBREDDITS = ["MachineLearningJobs", "computervision", "forhire",
              # freelance_forhire removed 2026-11-04: 404 (gone; last post seen 2026-07-16)
              "DataScienceJobs", "BigDataJobs",
              # job subs -> loose default gate (a domain OR engage term passes)
              "PythonJobs",
              # 2026-11-04: the subs behind sitewide search's >=6 hits (>=6 / search
              # hits since August): mljobs 6/60, menajobs 6/76 (MENA = Israel's
              # region), aijobs 2/14, freelances_forhire 3/8. A direct feed also
              # catches posts whose TITLE lacks "hiring"/"task".
              # menajobs removed 2026-12-13: 272 scored as a direct feed, 0 >=6
              "mljobs", "aijobs", "freelances_forhire",
              # discussion / firehose subs -> listed in INTENT_REQUIRED_SOURCES
              # below, so they need DOMAIN *and* ENGAGE to become candidates
              # LocalLLaMA removed 2026-12-13: 664 scored, 7 >=6, every one a
              # discussion or showcase, never a paid ask
              "hiring", "AI_Agents", "n8n", "automation", "deeplearning"]

# Sitewide Reddit search (search.rss, no key needed) - catches hiring posts in
# subs we don't poll.
#
# The `title:` field qualifier is what makes this usable: a plain keyword search
# ranks semantically and returns career-advice threads, seeker self-promos and
# SEO listicles (measured: 14/20 passed the gate, 0 were real leads). Anchoring
# on Reddit's title convention - [Hiring] = seeking someone, [Task] = paid task -
# surfaces actual gigs with budgets instead. r/search stays in
# INTENT_REQUIRED_SOURCES as the second line of defence.
REDDIT_SEARCHES = [
    'title:(hiring OR task) ("computer vision" OR OCR OR "image processing" OR "object detection")',
    'title:(hiring OR task) ("machine learning" OR "deep learning" OR "data science" OR "data visualization")',
    'title:(hiring OR task) (LLM OR RAG OR chatbot OR "AI agent" OR automation)',
    'title:(hiring OR task) (YOLO OR "video analytics" OR "data extraction" OR PDF OR invoice OR scanning)',
    # 60-day winners (2026-10-21): document-AI roles scored 10, and paid
    # AI-training/evaluation contracts were the most frequent >=6 kind
    'title:hiring ("document intelligence" OR "document AI" OR "document processing" OR "AI trainer")',
    'title:hiring ("AI training" OR "model evaluation" OR "expert contributors") (remote OR contract)',
    # 2026-11-04: more of the shapes that won (a $10 image-scraping pipeline, a
    # founder's remote ML contract). Cheap now that the home trickle reads one
    # feed a minute instead of bursting the whole list.
    'title:(hiring OR task) (opencv OR pytorch OR "image generation" OR "stable diffusion" OR "face recognition")',
    'title:(hiring OR task) (dashboard OR "power bi" OR tableau OR streamlit OR plotly)',
    'title:(hiring OR paid OR task) (MVP OR prototype OR "proof of concept") (AI OR vision OR ML OR LLM)',
    'title:(hiring OR task) (scraping OR scraper OR "web scraping" OR "data pipeline")',
    'title:(hiring OR task) (robotics OR drone OR satellite OR "medical imaging" OR lidar)',
]

# Sitewide search.rss answers HTTP 403 to every keyless client since 2026-11-10
# (www, old, .json, per-sub restrict_sr - all probed 2026-11-16). It had been 30%
# of all leads >=6, and 38 of its 54 good hits in 60 days came from subs we did
# not poll. So those subs are read directly (/new, limit 100) and filtered
# locally with the same title convention the search used; they keep the
# "r/search" label, hence the same INTENT_REQUIRED gate. Posting rates measured
# 2026-11-16: jobboardsearch ~1,350/day (~28 per trickle cycle), b2bforhire ~130,
# the rest 8-50. The real search comes back by itself once REDDIT_CLIENT_ID/SECRET
# are set (app-only OAuth, see reddit_fetcher._oauth_token).
REDDIT_SEARCH_SUBS = ["jobboardsearch", "b2bforhire", "programmers_forhire",
                      "hiddenjobsdev", "softwareengineerjobs", "developers_hire",
                      "forhirefreelance", "freelancing", "remoteaccountingroles",
                      "techjobs", "devjobs", "claudeworkflows", "remoteworking",
                      # 2026-11-17, measured on Arctic Shift (newest 100 posts, title
                      # filter + gate): passes per day 2.75 / 1.54 / 0.24 / 0.19 / 0.10,
                      # the rest under 0.1 but nearly free to read
                      "gameDevClassifieds", "RemoteJobs", "DevOpsJobs", "remotepython",
                      "WebDevJobs", "hiringcafe", "jobbit", "remotejs", "n8n_ai_agents",
                      "AI_developers"]
# Aggregator subs whose reposts carry their real topic in the TITLE and a
# "Type: Full-time" field in the body. r/jobboardsearch matched DOMAIN_RE in its
# footer ("AI Human Jobs" board name) on nurse/counsel/radiology ads: ~74 LLM
# calls a day for 0 leads >=6 since its November format. Replay of 1,687 scored
# posts (2026-12-13): title-domain + no Full-time field skips 1,109; every >=6
# among them is already gate_ai_training or gate_stale today.
REDDIT_TITLE_DOMAIN_SUBS = {"jobboardsearch"}
REDDIT_FT_FIELD_RE = re.compile(r"Type:\**\s*Full[\s_-]?time", re.IGNORECASE)
# Widened 2026-12-08: clients also title a post "Looking for ...", "Need a ...",
# "Freelance ...", or lead with the budget. Offers ("[For Hire]") that slip
# through still die at SEEKER_RE / PROMO_RE in the gate.
REDDIT_SEARCH_TITLE_RE = re.compile(
    r"\b(hiring|task|paid|looking\s+for|need(s|ed)?|seeking|wanted|contract|freelance|budget)\b"
    r"|\$\s?\d", re.I)
# Consecutive non-200, non-429 answers from one feed label before the trickle
# raises (-> one throttled Telegram alert). The 403 above ran 6 days unseen.
REDDIT_FEED_FAIL_ALERT = 30

# Home trickle (main.py --loop --only reddit_trickle,...): ONE Reddit feed per
# tick, rotating subs + searches. Measured 2026-11-04: anonymous Reddit allows
# about one request per 10-20 s window from ANY IP (x-ratelimit-remaining 0 after
# a single call), so bursting 19 feeds 7x/day in the cloud mostly collected 429s.
# One a minute, all day, reaches every feed about every 25 min.
# 40 s since 2026-11-17: the feeds come from Arctic Shift now, not Reddit, and 39
# feeds at 60 s would stretch a full round to ~40 min.
REDDIT_TRICKLE_SECONDS = int(env("REDDIT_TRICKLE_SECONDS", "40"))
# The cloud skips its Reddit jobs while the home trickle's heartbeat (GitHub repo
# variable, epoch seconds) is younger than this.
REDDIT_HOME_FRESH_SECONDS = 2 * 3600

# --- Discourse forum job categories (fetchers/discourse_fetcher.py) ----------
# (label, forum base, category JSON path, title filter or None). Probed
# 2026-12-08: all open logged-out, real dates, most asks have 0-5 replies.
# Estimated yield per week: make-hire 2-3, n8n-jobs 2, bubble 0.5-1, n8n-build
# 0.5, ros 0.3, opencv / imagesc / pytorch ~0.25 each (those three are the
# precise computer-vision ones). Dead or empty when probed, do not re-add
# without a new measurement: Hugging Face, Ultralytics, Roboflow, LangChain,
# OpenAI, Cursor, Streamlit, Retool, CrewAI, Latenode, Rasa, KNIME, Camunda;
# Make "Offer Help" (cat 75) is freelancers advertising, 0 client asks.
_DISCOURSE_PAY_TITLE_RE = re.compile(
    r"\b(hir(e|ing)|paid|pay(ing)?|budget|freelanc|contractor|quote|estimate|for\s+hire"
    r"|(looking|need|seeking)\s+(for\s+)?(someone|somebody|an?\s+(developer|dev|expert|freelancer)|help\s+building))\b",
    re.I)
DISCOURSE_FEEDS = [
    ("make-hire", "https://community.make.com", "/c/hire-a-pro/hire-help/74.json", None),
    ("n8n-jobs", "https://community.n8n.io", "/c/jobs/13.json", None),
    ("n8n-build", "https://community.n8n.io", "/c/help-me-build-my-workflow/36.json",
     _DISCOURSE_PAY_TITLE_RE),
    ("opencv", "https://forum.opencv.org", "/c/gigs-and-jobs/10.json", None),
    ("imagesc", "https://forum.image.sc", "/c/job-opportunities/11.json", None),
    ("bubble", "https://forum.bubble.io", "/c/jobs-freelance/13.json", None),
    ("pytorch", "https://discuss.pytorch.org", "/c/jobs/24.json", None),
    ("ros", "https://discourse.ros.org", "/c/jobs/15.json", None),
]
# --- Search API (fetchers/websearch_fetcher.py): LinkedIn posts + Facebook posts
# Tavily free tier: 1,000 searches a month, no card. 28 a day (4 per cloud pass)
# stays under it. A trial: see the fetcher's docstring for the switch-off rule.
TAVILY_API_KEY = env("TAVILY_API_KEY")
WEBSEARCH_ENABLED = env("WEBSEARCH_ENABLED", "1") in ("1", "true", "yes")
WEBSEARCH_DAILY_CAP = int(env("WEBSEARCH_DAILY_CAP", "30"))
WEBSEARCH_QUERIES_PER_RUN = int(env("WEBSEARCH_QUERIES_PER_RUN", "4"))
WEBSEARCH_TIME_RANGE = env("WEBSEARCH_TIME_RANGE", "week")
# The API's time_range is loose (a "5w" Facebook post came back under "week"), so
# age is checked again from the LinkedIn activity id / Facebook's own age marker.
WEBSEARCH_MAX_AGE_DAYS = int(env("WEBSEARCH_MAX_AGE_DAYS", "10"))
_LINKEDIN_POST_QUERIES = [
    '"looking for a freelance" computer vision engineer',
    '"looking for a freelancer" AI agent automation',
    '"need a contractor" OR "looking for a contractor" machine learning',
    '"freelance" OCR document extraction project help needed',
    '"recommend a" developer AI automation n8n freelance',
    'מחפש מומחה אוטומציה לעסק n8n',
    # 2026-12-09 dry run (44 queries, 56 gate survivors, ~15 real asks on reading):
    # the Hebrew LinkedIn queries and "looking for a consultant" / "to build AI
    # chatbot" returned no usable post and were dropped; these three are worded
    # like the real asks that did come back.
    '"I need" developer "AI agents" OR "AI agent" expert project',
    '"contract opportunity" OR "contractor role" AI engineer OR "machine learning"',
    '"looking to connect with" experts n8n OR "AI agents" OR "computer vision" project',
]


def websearch_queries() -> list[tuple[str, str, str]]:
    """(kind, domain, query), LinkedIn and Facebook interleaved. The Facebook
    half reuses the intent queries written for the DuckDuckGo path, minus the
    `site:` operator (the API takes the domain as a parameter)."""
    fb = [q.replace("site:facebook.com/groups", "").strip() for q in FB_POST_INTENT_QUERIES]
    out: list[tuple[str, str, str]] = []
    for i in range(max(len(_LINKEDIN_POST_QUERIES), len(fb))):
        if i < len(_LINKEDIN_POST_QUERIES):
            out.append(("linkedin", "linkedin.com", _LINKEDIN_POST_QUERIES[i]))
        if i < len(fb):
            out.append(("facebook", "facebook.com", fb[i]))
    return out


DISCOURSE_FIRST_DAYS = 4          # how far back a feed's first run reaches
DISCOURSE_TOPICS_PER_FEED = 8     # detail fetches per feed per run
DISCOURSE_GAP_SECONDS = 1.5
DISCOURSE_FAIL_ALERT = 12         # consecutive failed runs of one feed -> alert

# --- LinkedIn ---------------------------------------------------------------
# Logged-out "jobs-guest" endpoints; no account, no key. Searched with
# f_JT=P,C,T (part-time/contract/temporary) - but LinkedIn applies that filter
# loosely, so the FT gate still does the real work downstream.
LINKEDIN_QUERIES = ["computer vision", "OCR", "image processing",
                    "machine learning", "deep learning", "data visualization"]
# Israel searches run without the remote filter, so on-site IL gigs surface too
LINKEDIN_IL_QUERIES = ["machine learning", "computer vision", "algorithm"]
# Descriptions cost one request each; the rest roll over to the next run.
LINKEDIN_DETAIL_CAP = int(env("LINKEDIN_DETAIL_CAP", "15"))

# --- LinkedIn "Easy Apply" pass (f_AL=true) ----------------------------------
# Measured 2026-08-06 against the live guest endpoint: f_AL=true IS honoured
# (only 3/10 job ids overlapped the unfiltered baseline), unlike f_JT, which was
# ignored outright (10/10 identical to baseline, and every detail page said
# "Employment type: Full-time"). Easy Apply is therefore targetable at the QUERY
# level only - it cannot be detected per-job, because the logged-out detail page
# shows the same sign-in modal chrome
# ("apply-link-offsite...contextual-sign-in-modal") on every single job, with no
# applyUrl and no "Easy Apply" string. So the flag comes from which query found
# the job, never from parsing the page.
#
# Easy Apply skews heavily full-time, so expect most of this pass to gate out as
# gate_full_time - that is correct, not a bug. If the pass yields ~0 real leads
# over a few days, drop it rather than loosening FT_RE; no-full-time is a hard
# user rule. Volume is lower than the main pass, hence the 7-day window.
LINKEDIN_EASYAPPLY = env("LINKEDIN_EASYAPPLY", "1") in ("1", "true", "yes")
LINKEDIN_EASYAPPLY_QUERIES = ["computer vision", "machine learning",
                              "AI engineer", "data visualization"]
LINKEDIN_EASYAPPLY_TPR = env("LINKEDIN_EASYAPPLY_TPR", "r604800")  # 7 days

# --- Gmail IMAP (Facebook notifications, Upwork/Wellfound/LinkedIn alerts) ---
IMAP_HOST = env("IMAP_HOST", "imap.gmail.com")
IMAP_USER = env("IMAP_USER")            # your gmail address
IMAP_PASSWORD = env("IMAP_PASSWORD")    # Gmail *app password*, not your real one
IMAP_FOLDER = env("IMAP_FOLDER", "INBOX")
IMAP_LOOKBACK_DAYS = int(env("IMAP_LOOKBACK_DAYS", "3"))

# --- Facebook groups --------------------------------------------------------
# Bell reader (fb_bell.py): Facebook bundles a group's new posts into ONE bell entry
# that shows only the newest post's ~50 chars. The other posts have an id and no text.
# 51 of 87 entries in the first 2 days were bundles of 2-5 posts, and the two Claude
# asks Or wanted on 2026-11-24 sat inside one. A post with no text from these groups
# (where clients ask for work: tiers A-C of facebook_notify_list.md) was sent to
# Telegram as a bare link until 2026-12-01, when Or called every one of them
# irrelevant: a link with no text is not a lead. Now they are only counted in
# fb_bell.log; the feed reader below reads those posts with their text.
FB_BELL_LINK_GROUPS = set(filter(None, env("FB_BELL_LINK_GROUPS", ",".join([
    # A: work is posted here
    "1027511938680919", "1129872654348077", "367262456327", "freelancersnetworkingIL",
    "458346604817578", "1502756793303704", "freelance.hightech", "197859277728196",
    "216499291720732", "1920854911477422",
    # B: Israeli AI/automation communities (business owners ask "who can build ...")
    "cladue", "670451298474859", "1266824747259615", "automationisrael", "482067651607538",
    "israelaiorg", "aichatgptisrael", "397858149784670", "1958696927869936", "supertool",
    "ai.israel.official",
    # C: founders and agency owners (Israeli + outsourcing)
    "223303087850326", "startupforstartup", "datin1", "1057648599597645",
])).split(",")))

# Feed reader (fb_bell_ext, 2026-12-01, Or: "1 sounds good"). The bell missed a paid
# 100-150 NIS/h Claude Code ask in `cladue`: Facebook stopped listing that group in
# the bell after 2026-11-26, and a bell entry is ~50 chars anyway. So the extension
# also opens these groups' feeds, newest first, one group every few minutes, each
# group about every FB_FEED_GAP_MIN minutes (07:00-23:30), scrolls a few screens and
# reads the posts' text (cut at "See more": ~120-450 chars). No clicks, no typing.
# Start small (tier A + the two AI communities) and widen after a quiet week.
FB_FEED_GROUPS = [g for g in env("FB_FEED_GROUPS", ",".join([
    "cladue", "1027511938680919", "automationisrael", "1129872654348077", "367262456327",
    "freelancersnetworkingIL", "458346604817578", "1502756793303704", "freelance.hightech",
    "197859277728196", "216499291720732", "1920854911477422",
    # 2026-12-08, after the first week: all 3 leads Or marked good came from this
    # reader. Added the groups with leads >=6 in 30 days that it did not visit; the
    # bell went silent on the first one after 2026-11-27 (4 leads >=6 before that).
    # 18 groups at one per 4-min tick = each group about every 72 min.
    "startups.investors.entrepreneurs.mentors.founders", "482067651607538",
    "1958696927869936", "supertool", "1266824747259615", "high.tech.part.time.jobs.israel",
])).split(",") if g]
FB_FEED_GAP_MIN = int(env("FB_FEED_GAP_MIN", "45"))      # per group, +0-15 min jitter
FB_FEED_SCROLLS = int(env("FB_FEED_SCROLLS", "4"))

# public=True  -> scraped logged-out by facebook_public_fetcher (zero account risk)
# public=False -> private/closed; covered ONLY via email notifications
# Enable the scraper with FB_PUBLIC_ENABLED=1 in .env (Playwright required).
# "public" flags were verified by probing each group logged-out on 2026-07-04;
# re-check occasionally, as groups can flip their privacy setting.
FACEBOOK_GROUPS = [
    # --- Israel (the 6 you provided) ---
    {"slug": "freelance.hightech",   "name": "פרילנסרים בהייטק",                       "public": True,  "region": "IL"},
    {"slug": "197859277728196",      "name": "משרות פרילאנסר/שכיר בRemote",            "public": True,  "region": "IL"},
    {"slug": "ml.jobs.il",           "name": "ML & Data Science Jobs Israel",         "public": True,  "region": "IL"},
    {"slug": "1920854911477422",     "name": "דרושים מתכנתים ואנשי פיתוח",             "public": True,  "region": "IL"},
    {"slug": "1502756793303704",     "name": "מתכנתים פרילנסרים",                       "public": False, "region": "IL"},
    {"slug": "1831991027038183",     "name": "Computer Vision Israel",                "public": False, "region": "IL"},

    # --- Additional groups found by research and PROBED logged-out on 2026-07-04 ---
    # Israel (public, scraper-eligible):
    {"slug": "MDLI1",                       "name": "Machine & Deep Learning Israel",       "public": True,  "region": "IL"},
    {"slug": "367262456327",                "name": "Israel Freelance Developers",          "public": True,  "region": "IL"},
    {"slug": "freelancersnetworkingIL",     "name": "Freelancers Networking - Israel",      "public": True,  "region": "IL"},
    {"slug": "fullstack.developers.israel", "name": "Fullstack Developers Israel",          "public": True,  "region": "IL"},
    {"slug": "1129872654348077",            "name": "דרושים פרילנסרים וטאלנטים בדיגיטל",     "public": True,  "region": "IL"},
    # Global / USA (public, scraper-eligible):
    {"slug": "2954760687901402",            "name": "Data Science / ML / AI Freelance Jobs","public": True,  "region": "US"},
    # Confirmed PRIVATE (leads only via email, and only if you join + enable notifications):
    {"slug": "539394463145974",             "name": "Remote Jobs & Projects for Developers","public": False, "region": "US"},
    {"slug": "datasciencejob",              "name": "Referral - Data Science Jobs Worldwide","public": False, "region": "US"},

    # --- Round 2 research, PROBED 2026-07-06 ---
    # Verified PUBLIC (scraped):
    {"slug": "590668817677341",          "name": "דרושים מפתחי אפליקציות",          "public": True,  "region": "IL"},
    {"slug": "983052298867811",          "name": "דרושים מפתחים ומתכנתים",          "public": True,  "region": "IL"},
    {"slug": "279218118861800",          "name": "זירת פרילנסרים",                  "public": True,  "region": "IL"},
    # Verified PRIVATE (email channel only - join + enable notifications):
    {"slug": "1644220639231386",         "name": "מפתחים בשביל אחוזים",             "public": False, "region": "IL"},
    {"slug": "458346604817578",          "name": "דרושים - עבודות פרילנסרים",       "public": False, "region": "IL"},
    {"slug": "appsentrepreneur",         "name": "קהילת יזמים/סטארטאפים (Apps)",    "public": False, "region": "IL"},
    {"slug": "aimlpljobs",               "name": "AI/ML/Data Mining/Chatbots JOBS", "public": False, "region": "US"},
    {"slug": "aiautomationexperts",      "name": "AI Automation Experts",          "public": False, "region": "US"},
    {"slug": "saasfoundersnetwork",      "name": "SaaS Founders",                  "public": False, "region": "US"},
    {"slug": "LDNstartups",              "name": "London Startups",                "public": False, "region": "UK"},
    # PROBED 2026-07-12 (round 3) - verified PUBLIC:
    {"slug": "webJobsIsrael",            "name": "משרות WEB",                       "public": True,  "region": "IL"},
    {"slug": "DevJobsJLM",               "name": "Jobs for Devs JLM (Jerusalem)",   "public": True,  "region": "IL"},
    {"slug": "aisrael",                  "name": "AI ISRAEL - בינה מלאכותית",       "public": True,  "region": "IL"},
    {"slug": "676381365752971",          "name": "Python Jobs (Israel)",           "public": True,  "region": "IL"},
    {"slug": "148870019838894",          "name": "Data Science/ML Jobs",           "public": True,  "region": "US"},
    {"slug": "aijobsgroup",              "name": "AI gigs - Jobs in AI",           "public": True,  "region": "US"},
    # verified PRIVATE (email channel only):
    {"slug": "Mobile.Developers.Israel", "name": "Mobile Developers Israel",        "public": False, "region": "IL"},
    {"slug": "111444215533299",          "name": "עבודה למפתחי אינטרנט (Web Devs IL)","public": False, "region": "IL"},
    # STILL UNRESOLVED (throttle hit mid-probe both rounds; probe these FIRST
    # next time, before any other group):
    {"slug": "developersmeetstartups",   "name": "מתכנתים פוגשים סטארטאפים",        "public": None, "region": "IL"},
    {"slug": "1271378943826323",         "name": "AI Agents Developer Community",   "public": None, "region": "US"},
    {"slug": "chatbotjobs",              "name": "Chatbot Jobs - Freelance",       "public": None, "region": "US"},
    {"slug": "makeautomation",           "name": "Make (Integromat) Automation",   "public": None, "region": "US"},
    {"slug": "nodemation",               "name": "n8n Automation Community",        "public": None, "region": "US"},
    {"slug": "2133987156657804",         "name": "Freelance Developers and Projects","public": None, "region": "US"},
    {"slug": "Founder.CEOs",             "name": "Founder & CEOs",                 "public": None, "region": "US"},
    {"slug": "foundersspace",            "name": "Founders Space",                 "public": None, "region": "US"},
    {"slug": "UK.Software.Developers",   "name": "UK Software Developers Group",    "public": True, "region": "UK"},  # probed 2026-07-14
    {"slug": "ukstartupsgroup",          "name": "UK Startups Group",              "public": True, "region": "UK"},  # probed 2026-07-14
    # Round 4 research (2026-07-12): slugs VERIFIED to exist (title-tag or
    # Google-indexed snippet at the exact URL). public=None until probed.
    # Skipped on purpose: generic "freelance jobs" volume groups (spam farms).
    {"slug": "aibusinesstools",          "name": "AI Agents | n8n | Automation",    "public": None, "region": "US"},  # indexed posts are literal client gigs
    {"slug": "aiautomationagency.aaa",   "name": "AI Automation Agency",           "public": None, "region": "US"},
    {"slug": "3501761776707095",         "name": "AI Automation Agency Entrepreneurs","public": None, "region": "US"},
    {"slug": "ComputerVisionGroup",      "name": "Computer Vision",                "public": None, "region": "US"},
    {"slug": "remotestartupjobs",        "name": "Remote Tech Jobs",               "public": None, "region": "US"},
    {"slug": "inventivehub",             "name": "Remote Jobs - Inventive Hub",    "public": None, "region": "US"},
    {"slug": "556739801135588",          "name": "Jobs for Front-End Developers",   "public": None, "region": "US"},
    {"slug": "361717460552082",          "name": "Freelance KDP & Web Developers",  "public": None, "region": "US"},
    {"slug": "findyourcofounder",        "name": "Find Your Co founder",           "public": None, "region": "US"},
    {"slug": "freelanceuk",              "name": "Freelancers UK",                 "public": False, "region": "UK"},  # probed 2026-07-14: private
    {"slug": "devitjobsgroup",           "name": "Software Developer Jobs London/UK","public": True, "region": "UK"},  # probed 2026-07-14
]

# --- Public Telegram channels (read logged-out via t.me/s/<handle>) ----------
# Only channels VERIFIED to serve a public preview (probed 2026-07-06).
# Preview-disabled channels return a join-stub and are not listed here.
TELEGRAM_CHANNELS = [
    "israjobs",          # HighTech Israel Jobs (12.9K, RU/EN, active)
    "hightechforolims",  # Israeli hi-tech for olim (5.9K, EN, active)
    "gocodejobs",        # GoCode משרות (Hebrew, freelance-style posts, semi-active)
    "remote_ai_jobs",    # Remote AI/ML/DS jobs (7.6K, structured posts, active)
    "remotejobss",       # Remote Jobs firehose (154K, all fields - domain gate filters)
    "datasciencej",      # Data Science Jobs (8.3K, medium noise)
    # round 2 (verified 2026-07-06):
    "jobswipe",          # ערוץ המשרות הגדול - big Israeli jobs feed (Hebrew, daily)
    "jobs_sql",          # Data analyst / SQL / BI jobs (EN)
    "datajob",           # DS/ML/AI vacancies (RU, tech terms in EN - gate still works)
    "datasciencejobs",   # DS/AI vacancies #ai (RU/EN mix)
    "geekjobs",          # IT&Digital jobs w/ ATS links (RU/EN mix)
]

# sender-domain -> source label
# linkedin.com also sends invitations/InMail; those carry no /jobs/view/ links,
# so they parse to zero leads and cost nothing.
EMAIL_SOURCES = {
    "facebookmail.com": "facebook",
    "upwork.com": "upwork",
    "wellfound.com": "wellfound",
    "hi.wellfound.com": "wellfound",
    "angel.co": "wellfound",
    "linkedin.com": "linkedin/alert",
    "f5bot.com": "f5bot",      # Reddit/HN keyword alerts; leads get r/<sub> / hn labels
}

# --- Facebook group DISCOVERY (discover_fb_groups.py) -------------------------
# Finds groups that aren't in FACEBOOK_GROUPS yet. Probed 2026-08-06: DuckDuckGo
# HTML is the ONLY search engine still returning organic results from this IP
# (Bing, Startpage, Mojeek captcha-walled; Brave 429'd), so it is the single
# network surface - it degrades gracefully when it walls.
#
# Hebrew queries are load-bearing, not a nicety: Israeli clients post work in
# Hebrew, and the English-only queries never surface those groups.
FB_DDG_QUERIES = [
    # --- Israel: client-side groups (business owners posting work) ---
    'site:facebook.com/groups פרילנסרים',
    'site:facebook.com/groups "דרוש מתכנת"',
    'site:facebook.com/groups "דרוש מפתח"',
    'site:facebook.com/groups "מחפש מפתח" פרויקט',
    'site:facebook.com/groups דרושים תוכנה ישראל',
    'site:facebook.com/groups סטארטאפים יזמים ישראל',
    'site:facebook.com/groups "בינה מלאכותית" ישראל',
    'site:facebook.com/groups אוטומציה עסקים ישראל',
    'site:facebook.com/groups "ראייה ממוחשבת" OR "עיבוד תמונה"',
    'site:facebook.com/groups משרות הייטק פרילנס',
    # --- ENGLISH-SPEAKING WORLD, CLIENT SIDE (rewritten 2026-08-08) ---
    #
    # The old US/UK queries asked for DEVELOPER COMMUNITIES and that is exactly
    # why they failed: 0 good leads from 44 posts, while the Israeli "דרושים"
    # (wanted) groups produced all 10. The difference was never the country - it
    # is WHO POSTS. Devs talking to devs is not a lead source; founders and
    # business owners looking for someone to build a thing is.
    #
    # So every query below targets the buyer's phrasing, not the builder's, and
    # names like "Developers Group" / "Programmers Community" are deliberately
    # absent. Or works remotely, so all English-speaking markets qualify.
    'site:facebook.com/groups "looking for a developer"',
    'site:facebook.com/groups "need a developer" project',
    'site:facebook.com/groups "need an app built"',
    'site:facebook.com/groups "hire a freelancer" business',
    'site:facebook.com/groups startup founders network',
    'site:facebook.com/groups "SaaS founders"',
    'site:facebook.com/groups "agency owners" automation',
    'site:facebook.com/groups "small business owners" automation AI',
    'site:facebook.com/groups ecommerce store owners help',
    'site:facebook.com/groups entrepreneurs need help building',
    'site:facebook.com/groups "no code" founders build',
    'site:facebook.com/groups "AI automation agency" clients',
    'site:facebook.com/groups n8n OR make.com automation business',
    'site:facebook.com/groups outsourcing software projects clients',
    'site:facebook.com/groups "computer vision" OR OCR project help',
    # market-specific, same client-side framing
    'site:facebook.com/groups startup founders UK',
    'site:facebook.com/groups small business owners UK tech help',
    'site:facebook.com/groups startup founders Canada',
    'site:facebook.com/groups Australia business owners tech help',
    'site:facebook.com/groups "New Zealand" business owners website app',
    'site:facebook.com/groups Ireland startups founders',
    'site:facebook.com/groups "South Africa" business owners tech',
    'site:facebook.com/groups Singapore startups founders',
    'site:facebook.com/groups Dubai OR UAE entrepreneurs tech',

    # === EXPANSION 2026-08-09, after Or joined the first shortlist ===========
    # Three axes, because a single phrasing only ever finds one shape of group:
    # (1) more Hebrew phrasings, (2) US verticals - a client identifies by their
    # INDUSTRY ("Shopify store owners"), not by the technology they need, and
    # (3) the AI-tooling communities where automation buyers now congregate.

    # --- Israel, more phrasings ---
    'site:facebook.com/groups "מחפש פרילנסר"',
    'site:facebook.com/groups "דרושים מתכנתים"',
    'site:facebook.com/groups "בעלי עסקים" ישראל טכנולוגיה',
    'site:facebook.com/groups "בעלי עסקים קטנים" ישראל',
    'site:facebook.com/groups יזמים דיגיטליים ישראל',
    'site:facebook.com/groups "חנויות אונליין" OR "מסחר אלקטרוני" ישראל',
    'site:facebook.com/groups שיווק דיגיטלי ישראל בעלי עסקים',
    'site:facebook.com/groups "פיתוח אפליקציות" ישראל',
    'site:facebook.com/groups נדל"ן טכנולוגיה ישראל יזמים',
    'site:facebook.com/groups "סטארטאפ ישראלי" מייסדים',
    'site:facebook.com/groups "מיקור חוץ" פיתוח ישראל',
    'site:facebook.com/groups קהילת יזמים ישראל',

    # --- US / worldwide verticals: the buyer names their industry ---
    'site:facebook.com/groups "Shopify store owners"',
    'site:facebook.com/groups "Amazon FBA" sellers',
    'site:facebook.com/groups "real estate investors" technology',
    'site:facebook.com/groups "insurance agency" owners automation',
    'site:facebook.com/groups "law firm" owners technology',
    'site:facebook.com/groups "medical practice" owners software',
    'site:facebook.com/groups "restaurant owners" technology',
    'site:facebook.com/groups "construction" business owners software',
    'site:facebook.com/groups "logistics" OR "trucking" business owners software',
    'site:facebook.com/groups "manufacturing" business owners automation',
    'site:facebook.com/groups "coaches" OR "consultants" automation clients',
    'site:facebook.com/groups "marketing agency owners"',
    'site:facebook.com/groups "digital agency" owners outsourcing',
    'site:facebook.com/groups "ecommerce entrepreneurs"',
    'site:facebook.com/groups "dropshipping" store owners help',

    # --- AI tooling communities: where automation buyers gather now ---
    'site:facebook.com/groups "n8n" community',
    'site:facebook.com/groups "make.com" OR integromat community',
    'site:facebook.com/groups zapier automation community',
    'site:facebook.com/groups "GPT" builders business',
    'site:facebook.com/groups "AI agents" business owners',
    'site:facebook.com/groups "ChatGPT for business"',
    'site:facebook.com/groups "AI tools" for entrepreneurs',
    'site:facebook.com/groups "prompt engineering" business',
    'site:facebook.com/groups "computer vision" OR "image recognition" business',
    'site:facebook.com/groups "document automation" OR "invoice automation"',

    # --- more English markets ---
    'site:facebook.com/groups "United States" small business owners tech',
    'site:facebook.com/groups Texas OR Florida business owners technology',
    'site:facebook.com/groups "New York" startups founders tech',
    'site:facebook.com/groups California startup founders',
    'site:facebook.com/groups Toronto OR Vancouver startups founders',
    'site:facebook.com/groups Sydney OR Melbourne business owners tech',
    'site:facebook.com/groups India startups founders outsourcing',
    'site:facebook.com/groups Europe remote startup founders',
    'site:facebook.com/groups "Middle East" entrepreneurs technology',
    'site:facebook.com/groups "remote work" entrepreneurs hiring',
]

# --- Facebook POST search (fbsearch_fetcher) ---------------------------------
# Finds individual posts through the search index instead of scraping Facebook,
# which is impossible from any datacenter IP (measured: every surface redirects
# to login.php, 0 leads across three cloud runs). Zero facebook.com requests.
#
# Intent phrasing, not topic phrasing: a client writes "looking for a developer",
# never "computer vision engineer wanted". Bilingual, because the Israeli half of
# the pipeline is where the measured yield is.
FB_POST_INTENT_QUERIES = [
    'site:facebook.com/groups "looking for a developer"',
    'site:facebook.com/groups "need a developer"',
    'site:facebook.com/groups "need an app built"',
    'site:facebook.com/groups "looking for a freelancer" project',
    'site:facebook.com/groups "anyone know a developer"',
    'site:facebook.com/groups "computer vision" freelance project',
    'site:facebook.com/groups OCR "extract data" project',
    'site:facebook.com/groups "AI automation" "looking for someone"',
    'site:facebook.com/groups "machine learning" consultant needed',
    'site:facebook.com/groups "דרוש מפתח"',
    'site:facebook.com/groups "מחפש מפתח" פרויקט',
    'site:facebook.com/groups "דרוש פרילנסר"',
    'site:facebook.com/groups "מחפשת מפתח" OR "מחפשים מפתח"',
    'site:facebook.com/groups "ראייה ממוחשבת" OR "עיבוד תמונה" פרויקט',
    'site:facebook.com/groups אוטומציה "מחפש מישהו"',
    # recommendation asks - how Israelis hire in a group (2026-10-20)
    'site:facebook.com/groups "ממליצים על מפתח" OR "ממליצים על מתכנת"',
    'site:facebook.com/groups "מישהו מכיר מפתח" OR "מישהו מכיר מתכנת"',
    'site:facebook.com/groups "מחפש מישהו שיבנה" OR "מחפשת מישהו שיבנה"',
    'site:facebook.com/groups "המלצה על" "בינה מלאכותית" OR AI מפתח',
    'site:facebook.com/groups "can anyone recommend" developer AI OR "computer vision"',
    'site:facebook.com/groups subcontract "computer vision" OR "machine learning" OR OCR',
    'site:facebook.com/groups "white label" AI developer',
    # phrasings of the 60-day winners (2026-10-21 review): Israeli owners ask
    # for someone "who knows how to" automate a concrete chore
    'site:facebook.com/groups "מחפש מפתח AI" OR "מחפש מפתח אוטומציה"',
    'site:facebook.com/groups "מחפש מישהו שיודע" אוטומציה OR AI OR חשבוניות',
    'site:facebook.com/groups חשבוניות אוטומציה OR "חילוץ נתונים" OR "סריקת מסמכים"',
    'site:facebook.com/groups "AI developer" "needed urgently" OR "looking for"',
    # groups that produced >=5 leads via the index but are not in FACEBOOK_GROUPS
    'site:facebook.com/groups/talkingautomation',
    'site:facebook.com/groups/752790164383176',
    'site:facebook.com/groups/system.automation.ai.agents.n8n.zapier.ifttt',
    'site:facebook.com/groups/2045714238815121',
    'site:facebook.com/groups/332087790866175',
    'site:facebook.com/groups/1697893427122178',
]

# Groups worth querying individually - the curated public ones the scraper can
# no longer read. Built at call time so newly promoted groups are included.
# 20 since 2026-11-16, Israeli groups first: at 12 in config order, five public
# Israeli groups never got a query, and Israel is where the good FB leads were.
FB_POST_GROUP_QUERY_CAP = int(env("FB_POST_GROUP_QUERY_CAP", "20"))


def fb_post_queries() -> list[str]:
    """Intent queries interleaved with per-group queries.

    Interleaved rather than concatenated because DDG allows only ~2 queries per
    IP: a run must get a mix, not fifteen intent queries before the first group.
    """
    public = [g for g in FACEBOOK_GROUPS if g.get("public")]
    public.sort(key=lambda g: g.get("region") != "IL")      # stable: IL first
    groups = [g["slug"] for g in public][:FB_POST_GROUP_QUERY_CAP]
    per_group = [f"site:facebook.com/groups/{s}" for s in groups]
    out: list[str] = []
    for i in range(max(len(FB_POST_INTENT_QUERIES), len(per_group))):
        if i < len(FB_POST_INTENT_QUERIES):
            out.append(FB_POST_INTENT_QUERIES[i])
        if i < len(per_group):
            out.append(per_group[i])
    return out


# Reddit's search.rss is keyless and does not captcha - the same property that
# made it the reliable surface for WhatsApp discovery. Added 2026-08-08 after
# DuckDuckGo challenged BOTH the home IP and the GitHub runner (HTTP 202), which
# left the DDG surface effectively dead. People post FB group links in threads
# about finding freelance work, so the recall is real if narrower than a search
# engine's.
FB_REDDIT_QUERIES = [
    '"facebook.com/groups" freelance developer',
    '"facebook.com/groups" hiring developers',
    '"facebook.com/groups" "computer vision" OR "machine learning"',
    '"facebook.com/groups" AI automation clients',
    '"facebook.com/groups" israel developers',
    '"facebook.com/groups" remote work projects',
]

# Relevance = distinct keyword hits in the group NAME (same shape as the
# WhatsApp scorer). Bilingual on purpose.
FB_RELEVANT_RE = re.compile(
    r"(freelanc|פרילנס|הייטק|high[\s-]?tech|\bAI\b|בינה מלאכותית|machine learning"
    r"|למידת מכונה|deep learning|computer vision|ראייה ממוחשבת|עיבוד תמונה"
    r"|\bdata\b|דאטה|\bML\b|\bdev\b|developer|פיתוח|מתכנתים|מפתחים|jobs|משרות"
    r"|עבודה|דרושים|\bgig\b|startup|סטארטאפ|יזמים|python|תכנות|אלגוריתמ|algorithm"
    r"|automation|אוטומציה|project|פרויקט|outsourc|מיקור חוץ"
    # CLIENT-SIDE signals, added 2026-08-08. These are the words that appear in
    # the name of a group where someone BUYS work rather than performs it, which
    # is the distinction that separated Israel's 10 good leads from US/UK's 0.
    r"|founder|entrepreneur|\bowners?\b|\bSaaS\b|agency|ecommerce|e-commerce"
    r"|small business|\bclients?\b|hiring|\bneed a\b|looking for)", re.IGNORECASE)

# Groups that match the domain words but never carry client work. Same lesson as
# WA_NOISE_RE: on the WhatsApp run, student-cohort groups dominated the search
# surface and three of them scored high enough to trigger a Telegram ping.
# "buy/sell", "second hand" etc. catch the huge Israeli marketplace groups.
FB_NOISE_RE = re.compile(
    r"(internship|training\s+program|freshers?|batch\s*\d|cohort|semester|admission"
    r"|m\.?tech|b\.?tech|\bmba\b|\bmsc\b|\bbsc\b|placement|college|university|alumni"
    r"|meetup|\bevents?\b|webinar|\bcourse\b|קורס|bootcamp|סדנה"
    r"|יד שנייה|יד שניה|second\s*hand|buy\s*(and|&)\s*sell|קנייה ומכירה|מכירות"
    r"|dating|שידוכים|memes|בדיחות"
    # English DEV-COMMUNITY groups: devs talking to devs. Measured 0 good leads
    # from 44 posts. Hebrew "דרושים מפתחים" is the opposite - clients wanting
    # devs - so this stays English-only on purpose.
    r"|developers?\s+(group|community|club|forum|network|hub)"
    r"|programmers?\s+(group|community|club|forum)"
    r"|coding\s+(group|community|club|help)|code\s+newbies?"
    r"|learn\s+(to\s+)?(code|programming|python)|study\s+group"
    r"|interview\s+(prep|questions)|leetcode|hackathon)", re.IGNORECASE)

# --- WhatsApp group DISCOVERY (never automated - see discover_whatsapp_groups) -
# WhatsApp has no logged-out read surface, so the agent only finds joinable
# groups and the user joins them by hand. Reddit search is the reliable free
# surface; DDG frequently captcha-walls and is skipped when it does.
WHATSAPP_REDDIT_QUERIES = [
    '"chat.whatsapp.com" freelance',
    '"chat.whatsapp.com" "machine learning"',
    '"chat.whatsapp.com" "data science"',
    '"chat.whatsapp.com" AI developers',
    '"chat.whatsapp.com" hiring',
]
# Widened 2026-08-09. The first pass ran five generic strings and surfaced
# mostly student-cohort groups; nothing here targeted Or's actual niche. These
# add the CV/OCR/automation vocabulary and the Hebrew job-posting phrasings that
# Israeli groups name themselves with. WA_NOISE_RE still kills the cohort junk.
WHATSAPP_DDG_QUERIES = [
    # worldwide, English
    "site:chat.whatsapp.com freelance AI",
    'site:chat.whatsapp.com "computer vision"',
    "site:chat.whatsapp.com data science",
    'site:chat.whatsapp.com "deep learning" jobs',
    "site:chat.whatsapp.com OCR OR document AI",
    'site:chat.whatsapp.com "AI automation" n8n',
    'site:chat.whatsapp.com "remote developer" jobs',
    'site:chat.whatsapp.com "AI jobs"',
    # Israel / Hebrew
    "site:chat.whatsapp.com פרילנסרים",
    "site:chat.whatsapp.com הייטק",
    "site:chat.whatsapp.com בינה מלאכותית",
    "site:chat.whatsapp.com ראייה ממוחשבת",
    "site:chat.whatsapp.com דרושים מפתחים",
    "site:chat.whatsapp.com משרות הייטק ישראל",
    "site:chat.whatsapp.com אוטומציה עסקים",
    # 2026-10-20, Or: "part time, contract, freelance - only relevant ones". The
    # first lists were full-time job boards; these aim at gig/contract groups
    # and at the people who buy the work.
    'site:chat.whatsapp.com "part time" developers',
    'site:chat.whatsapp.com "contract" developers remote',
    'site:chat.whatsapp.com freelance gigs projects',
    'site:chat.whatsapp.com "freelance developers"',
    'site:chat.whatsapp.com founders "looking for" developer',
    'site:chat.whatsapp.com agency owners outsourcing',
    "site:chat.whatsapp.com משרה חלקית פיתוח",
    "site:chat.whatsapp.com פרויקטים לפרילנסרים",
    "site:chat.whatsapp.com יזמים בעלי עסקים",
    "site:chat.whatsapp.com פרילנס הייטק",
]

# Group NAMES, shared by the night hunt's ranking (wa_night._rank) and the
# phone's join order (wa_phone._priority). Or wants part-time / contract /
# freelance work only, so:
#   FREELANCE - the work itself is gig/contract/part-time
#   BUYER     - the people who pay for it talk there (founders, CTOs, owners)
#   SKIP      - measured or obviously full-time-only / wrong side: the
#               "Secret <X> Jobs" bot feeds (100% full-time on 2026-10-20),
#               career-coaching and job-SEEKER communities, and boards for
#               roles Or doesn't do (DevOps, QA, cyber, marketing, embedded...)
WA_FREELANCE_GROUP_RE = re.compile(
    r"(freelanc|פרילנס|part[\s-]?time|משרה\s+חלקית|חלקיות|contract(or|s)?\b|gigs?\b"
    # not "project managers" / "מנהלי פרויקטים": a construction job board passed on that
    r"|projects?\b(?!\s*manag)|(?<!מנהלי\s)פרויקטים|outsourc|\bremote\b|מהבית)", re.IGNORECASE)
WA_CV_GROUP_RE = re.compile(
    r"(computer\s*vision|\bCV\b|ראייה\s+ממוחשבת|ראיה\s+ממוחשבת|image\s+processing|עיבוד\s+תמונה"
    r"|opencv|yolo|machine\s+vision|medical\s+imaging|\bOCR\b|object\s+detection|lidar"
    r"|remote\s+sensing|vision\s+AI|robotics?|רובוטיקה)", re.IGNORECASE)
WA_BUYER_GROUP_RE = re.compile(
    r"(founders?|\bCEO\b|\bCTO\b|\bCPO\b|\bVP\b|יזמים|יזמות|בעלי\s+עסקים|agency|agencies"
    r"|saas|e-?commerce|startups?\b|סטארטאפ|product\s+managers?\s+(club|forum|community)"
    # client/work-passing communities (2026-10-20): where work is asked for or handed on
    r"|מנהלי\s+מוצר|העברת\s+(עבודות|פרויקטים)|לעסקים|אוטומצי(?:ה|ות)|n8n|no[\s-]?code|make\.com"
    r"|zapier|small\s+business|business\s+owners|עצמאים|עסקים\s+קטנים|מעבירים\s+עבודות"
    r"|(?<!מנהלי\s)פרוייקטים"
    # Israeli business communities (2026-12-06): city / regional / industrial-zone owners
    r"|קהיל[תה]\s+(?:ה)?עסקים|עסקים\s+(?:ב(?!מכירה)|מרחבי)|אזור\s+(?:ה)?(?:תעשי|תעסוקה)"
    r"|א\.\s*(?:ה)?תעשי|נטוורקינג|דרופשיפינג|dropship|ספקים\s+ל|ux\s*/\s*ui)",
    re.IGNORECASE)
WA_SKIP_GROUP_RE = re.compile(
    r"(secret\s+(?!freelance|remote|machine)[\w&\s]+jobs?\b|career|קריירה|מחפשי\s+עבודה|job\s*seekers?|referal+y?|מנוסים"
    r"|seniors\s+of\s+the\s+future|talents?\b|olim|עולים|devops|\bQA\b|בודק|cyber|סייבר"
    r"|marketing|שיווק|embedded|הנדסאים|טכנאים|מערכות\s+מידע|project\s+managers?\s+jobs"
    r"|executives?\b|נשים\s+בהייטק|מחפשים\s+עבודה|בכיר|ג'וניור|junior|ניהול|\bSEO\b|\bPPC\b"
    r"|קידום\s+אתרים|נדל\"?ן|real\s+estate|adtech)", re.IGNORECASE)
# A join sheet whose DESCRIPTION says full-time only is skipped unless it also
# names freelance/contract work (wa_phone._sheet_ok).
WA_FT_ONLY_SHEET_RE = re.compile(
    r"(משרות?\s+מלאות?|משרה\s+מלאה|full[\s-]?time\s+(only|positions?|roles?|jobs?)"
    r"|קורות\s+חיים|send\s+(your\s+)?resume|recruit(er|ers|ing)|גיוס|מגייס)",
    re.IGNORECASE)
# A job-board TITLE ("משרות ...", "דרושים ...", "... Jobs") is skipped on the join
# sheet unless it also names freelance/contract work, buyers or Or's CV niche:
# 43 joined groups, mostly boards like these, produced 0 leads (2026-10-23).
WA_JOB_BOARD_TITLE_RE = re.compile(r"(משרות|משרה|דרושים|דרושות|\bjobs?\b|\bhiring\b|לוח)",
                                   re.IGNORECASE)
# A new night list re-arms --join-all by itself (Or chose join-all, 2026-10-22),
# unless a burst was paused by repeated failures (then it waits for --join-all on).
WA_JOIN_ALL_AUTO = env("WA_JOIN_ALL_AUTO", "1") in ("1", "true", "yes")
# A joined group stops being opened once its last 7 days held at least this
# many messages and this share of them gated as full-time job cards
# (wa_phone._autoskip_codes) - WA_SKIP_GROUP_RE by measurement, not by name.
WA_AUTOSKIP_MIN_MSGS = int(env("WA_AUTOSKIP_MIN_MSGS", "20"))
WA_AUTOSKIP_FT_SHARE = float(env("WA_AUTOSKIP_FT_SHARE", "0.9"))
# ...and groups that are pure chatter: >= this many messages in the window and
# none scored >= 5 or became a question (wa_phone._autoskip_codes, 2026-11-11)
WA_DEADSKIP_DAYS = int(env("WA_DEADSKIP_DAYS", "21"))
WA_DEADSKIP_MIN_MSGS = int(env("WA_DEADSKIP_MIN_MSGS", "40"))
# a joined group with >= MIN messages in DAYS and no lead >= 6 is not opened
WA_NOLEAD_DAYS = int(env("WA_NOLEAD_DAYS", "30"))
WA_NOLEAD_MIN_MSGS = int(env("WA_NOLEAD_MIN_MSGS", "20"))
# ❓ question pushes from group chat: off (Or, 2026-12-06: they were chat noise)
QUESTION_PUSH = env("QUESTION_PUSH", "0") == "1"

# --- Night search rotation ----------------------------------------------------
# DuckDuckGo challenges an IP after ~1-2 queries, so the three query families
# cannot each keep their own budget - they share ONE. Weighted toward post
# search because that finds leads tonight, while group discovery only finds
# doors that still need Or to walk through them.
NIGHT_SEARCH_WEIGHTS = {"fbpost": 2, "fbgroup": 1, "wa": 1}
NIGHT_SEARCH_PER_RUN = int(env("NIGHT_SEARCH_PER_RUN", "2"))

# --- Auto-reply (Reddit only) -------------------------------------------------
# Freelancer.com was dropped 2026-08-06 after the trial: bid floods (20+ bids on
# every real project) and budgets far below Or's rate. Reddit is the only channel
# left with a legitimate posting API; Facebook stays manual by policy.
# Off by default. REPLY_MODE=approve queues drafts for your explicit approval
# (python main.py --replies / --approve-reply); "auto" sends immediately - only
# switch to auto after you've reviewed a batch of drafts and trust them.
REPLY_ENABLED = env("REPLY_ENABLED", "0") in ("1", "true", "yes")
REPLY_MODE = env("REPLY_MODE", "approve")          # approve | auto
REPLY_MIN_SCORE = int(env("REPLY_MIN_SCORE", "8"))  # only reply to strong leads
REPLY_DAILY_CAP = int(env("REPLY_DAILY_CAP", "8"))  # max sends/day across channels
# Your standing instructions to the LLM for choosing WHICH leads get a reply
# and what to emphasize. Edit freely in .env (single line).
REPLY_DIRECTION = env("REPLY_DIRECTION", (
    "Reply only to genuine freelance/contract/POC opportunities in computer vision, "
    "OCR/document intelligence, image processing, machine learning, algorithms, "
    "data visualization, or AI-integrated web/apps. Skip: full-time-only roles, "
    "agencies collecting CVs, vague posts with no real project, anything needing "
    "on-site presence outside Israel, budgets under $200."))

# --- Notification routing ---------------------------------------------------
# Lowered 8 -> 6 on 2026-08-10. At 8, a score-7 lead never reached the phone -
# the $100-150/hr Tel Aviv CV contract sat waiting for a daily digest while the
# competition replied. On a direct channel the first credible answer usually
# wins, so anything worth acting on is pushed immediately. Volume stays sane
# because the gate, freshness and budget rules already did the filtering, and Or
# can retune this from his phone by replying "less" or "more".
PUSH_THRESHOLD = int(env("PUSH_THRESHOLD", "6"))      # >= this -> instant push
DIGEST_THRESHOLD = int(env("DIGEST_THRESHOLD", "6"))  # >= this -> daily digest
DIGEST_HOUR = int(env("DIGEST_HOUR", "18"))           # local time
# Draft a copy-paste first-contact reply for pushed leads (Gemini only; a few
# extra calls per day at most). Set PITCH_DRAFTS=0 to disable.
PITCH_DRAFTS = env("PITCH_DRAFTS", "1") in ("1", "true", "yes")
# scorer.confirm_client: one "who wrote this?" check before any push (2026-12-01)
CONFIRM_CLIENT = env("CONFIRM_CLIENT", "1") in ("1", "true", "yes")
# Or's public case-study page, appended to every pitch draft (GitHub Pages,
# repo orzil/orzil.github.io). Empty disables it.
PORTFOLIO_URL = env("PORTFOLIO_URL", "https://orzil.github.io")
# Turn gate-rejected FULL-TIME job posts into outbound "pitch contract capacity"
# prospects. Off since 2026-10-22: Or saw them on Telegram as full-time jobs and
# asked for none. Agency and funding-news prospects are unaffected.
OUTBOUND_FULLTIME = env("OUTBOUND_FULLTIME", "0") in ("1", "true", "yes")

# --- HTTP -------------------------------------------------------------------
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

# --- Keyword pre-gate (loose on purpose: recall > precision) -----------------
_DOMAIN_EN = [
    r"computer\s+vision", r"\bOCR\b", r"image\s+processing", r"object\s+detection",
    r"machine\s+learning", r"\bML\b", r"deep\s+learning", r"neural\s+net",
    r"data\s+vi[sz]", r"visuali[sz]ation", r"algorithm", r"segmentation",
    r"classification", r"\bLLM\b", r"\bGPT\b", r"\bRAG\b", r"chatbot",
    r"\bAI\b", r"artificial\s+intelligence", r"document\s+(processing|intelligence|extraction)",
    r"video\s+analytics", r"anomaly\s+detection", r"point\s*cloud", r"\b3D\s+reconstruction",
    # Practitioner vocabulary. Added 2026-08-08 after the user picked out a YOLO
    # defect-detection POC as the best lead of the batch - and it turned out to
    # have passed the gate only by incidentally containing "AI". None of the
    # words people ACTUALLY use for this work were in the list, so the whole
    # category was surviving on luck.
    r"\bYOLO\w*\b", r"opencv", r"roboflow", r"ultralytics", r"detectron",
    r"defect\s+detection", r"bounding\s+box", r"pose\s+estimation", r"keypoint",
    r"image\s+(classification|recognition|annotation|labell?ing)",
    r"tesseract", r"paddle\s*ocr", r"\bLayoutLM\b", r"handwrit",
    r"fine[\s-]?tun", r"\binference\b", r"embedding", r"vector\s+(db|database|search)",
    r"text\s+extraction", r"invoice\s+(parsing|extraction|processing)",
    # Widened 2026-10-06 (gate audit: `offtopic` was the only real over-killer at
    # 2% false negatives). Adjacent niches Or can deliver: inspection, medical and
    # remote-sensing imagery, perception, document AI, SMB automation, dashboards.
    r"machine\s+vision", r"(visual|quality|optical)\s+inspection", r"medical\s+imag",
    r"\bDICOM\b", r"radiolog", r"satellite|aerial\s+imag|drone\s+imag|remote\s+sensing",
    r"\bLiDAR\b", r"\bSLAM\b", r"robot\w*\s+perception", r"\bVLM\b", r"multi-?modal",
    r"stable\s+diffusion|image\s+generation", r"(intelligent|smart)\s+document",
    r"\bIDP\b", r"(pdf|receipt|form)\s+(parsing|extraction|data)", r"\bRPA\b",
    r"(ai|workflow|process)\s+automation", r"ai\s+agents?", r"\bdashboards?\b",
    r"data\s+(pipeline|annotation|labell?ing)", r"synthetic\s+data", r"edge\s+(ai|inference)",
    # 2026-11-16: the SMB-automation stack was only in _STRONG_EN, so "אוטומציה
    # בn8n" style asks died as offtopic. No \b: a Hebrew prefix glues on ("בn8n").
    r"n8n", r"make\.com", r"zapier", r"(web\s+)?scrap(ing|er)", r"\bAPI\s+integration",
    # 2026-12-08: holes found by reading the gate against how clients write.
    # "ChatGPT" never matched \bGPT\b, "chat bot" never matched "chatbot", and
    # the tool names business owners ask about were only in AI_BUILD_RE.
    # Lookarounds, not \b: a Hebrew prefix glues on ("בClaude").
    r"chat\s+bot", r"(?<![a-z])(chat\s?gpt|claude|openai|langchain|llamaindex|agentic)(?![a-z])",
    r"(?<![A-Za-z])MCP(?![A-Za-z])", r"voice\s+(agent|bot|ai)", r"prompt\s+engineer",
    r"(whatsapp|telegram|discord|slack|trading|voice|sms)\s+bots?\b",
    r"(?<![a-z])(airtable|gohighlevel|vapi|retell)(?![a-z])",
]
# Hebrew client vocabulary that is too weak to count as a STRONG term (it must
# not rescue spam or turn chat into a "question" lead), but is how Israeli
# business owners ask for this work in Facebook/WhatsApp groups. Measured
# 2026-11-16 on synthetic client posts: "מי בונה בוטים לטלגרם?", "סקרייפינג...
# בתשלום", "מי יכול לבנות לי אפליקציה? אשלם טוב" all died as gate_offtopic.
_DOMAIN_HE_WEAK = [
    r"(?<![א-ת])[הלבו]?(צ['׳]?אט)?בוט(ים)?(?![א-ת])", "סקרייפינג", "אינטגרצי",
    "אפליקצי", r"(בניית|לבנות|שיבנה|לפתח|פיתוח)\s+(לי\s+|לנו\s+)?(אתר|מערכת|כלי|מוצר|MVP)",
    "סוכן AI", "סוכן בינה", r"(?<![א-ת])[הלבו](AI|GPT|LLM)(?![a-z])",
]
_DOMAIN_HE = [
    "ראייה ממוחשבת", "ראיה ממוחשבת", "עיבוד תמונה", "למידת מכונה",
    "בינה מלאכותית", "אלגוריתם", "זיהוי אובייקטים", "מודל שפה",
    "דאטה", "ויזואליזציה", "עיבוד וידאו", "זיהוי טקסט", "לגורתם",
    "זיהוי תמונה", "בקרת איכות", "הדמיה רפואית", "אוטומצי", "סוכני AI",
    "דשבורד", "חשבוניות", "סריקת מסמכים", "בינה מלאכותית יוצרת",
    # 2026-12-08 ("אוטומצי" above also covers the plural "אוטומציות", missed before)
    "למידה עמוקה", "רשתות נוירונים", "זיהוי פנים", "זיהוי כתב", "סוכן קולי", "סוכנים קוליים",
]
_ENGAGE_EN = [
    r"freelanc", r"contract", r"\bPOC\b", r"proof\s+of\s+concept", r"part[\s-]?time",
    r"hourly", r"\bgig\b", r"project", r"consultant", r"looking\s+for", r"hiring",
    r"\[hiring\]", r"budget", r"outsourc",
    # a request for a PERSON is hiring intent: "can anyone recommend a CV developer?"
    r"(recommend|know)\s+(a|an|any|some(one|body)?)\s+[\w\s/-]{0,40}?(developer|engineer|freelancer"
    r"|expert|consultant|programmer|agency|studio|company)",
]
_ENGAGE_HE = [
    "פרילנסר", "פרילנס", "מיקור חוץ", "פרויקט", "פרוייקט", "משרה חלקית",
    "דרוש", "דרושה", "תקציב", "יועץ", "עבודה מהבית",
    # Bare "מחפש/מחפשים" was hiring intent until 2026-12-01; it matched "מצאתי את
    # עצמי מחפשת פרוטוקול" (a product launch) and "מחפשים עבודה?" (an employer ad),
    # both pushed. Now it needs WHO or WHAT is sought within two words.
    r"(?<![א-ת])[וש]?מחפש(?:ת|ים|ות)?\s+(?:[^\s]+\s+){0,2}?(?:מפתח|מתכנת|פרילנסר|מישהו|מישהי|מומחה"
    r"|איש|אשת|אנשי|חברה|חברת|עזרה|מי\s+ש|יועץ|יועצת|סטודיו|צוות|נותן|נותנת|ספק|פתרון|מהנדס"
    r"|מעצב|מ[וןנ]רה|מדריך|ליווי|מלווה|מנטור|בונה|freelancer|developer|dev\b|engineer|expert)",
    # "מישהו מכיר / ממליצים על מפתח..." - the Israeli way of hiring in a group
    r"(מכיר|מכירה|מכירים|ממליץ|ממליצה|ממליצים|המלצה|המלצות)\s+(על\s+|ל)?(מפתח|מתכנת|פרילנסר|מומחה|יועץ"
    r"|חברה|חברת|סטודיו|מישהו\s+ש|מישהי\s+ש)",
    # 2026-11-16: the plain ways a client asks in a group. "צריך" alone is too
    # common, so it must be followed by who/what is needed.
    r"מי\s+(יכול|יכולה|יודע|יודעת|עושה|בונה|מפתח)", "בתשלום", "אשלם",
    r"(מישהו|מישהי)\s+ש(יבנה|תבנה|יעשה|עושה|בונה|יודע|מתמחה|יפתח)",
    r"צריכ?(ה|ים)?\s+(מישהו|מישהי|מפתח|מתכנת|מומחה|פרילנסר|עזרה\s+ב)",
    r"יש\s+(פה|כאן)\s+(מישהו|מישהי)\s+ש",
]

# Russian hire wording, for the Telegram job channels (2026-12-13)
_ENGAGE_RU = [r"ищем", r"ищу", r"нужен", r"нужна", r"нужны", r"требуется", r"фриланс",
              r"проект"]

DOMAIN_RE = re.compile("|".join(_DOMAIN_EN + _DOMAIN_HE + _DOMAIN_HE_WEAK), re.IGNORECASE)
ENGAGE_RE = re.compile("|".join(_ENGAGE_EN + _ENGAGE_HE + _ENGAGE_RU), re.IGNORECASE)

# Client-ask floor (scorer.enforce_client_ask), 2026-11-21. Or's example from a
# Facebook group, "מחפש מישהו/י שיודעים לבנות סוכן AI קולי לעסקים", scored 2/10:
# the 7B model reads "no budget, vague scope" as weakness, but a direct-channel ask
# almost never states either. A SHORT post on a direct channel that asks for a person
# to build an AI/CV thing is floored at CLIENT_ASK_FLOOR, unless the model flagged it
# as an offer, full-time, low pay, location-locked, equity or advice. Replayed over
# 30 days of stored leads it lifted 1 post: such asks are rare in what the agent reads.
# 2026-11-24: two posts Or wanted within a minute scored 4 and 3 and were never pushed:
# "מחפשת מורה פרטי לכמה שיעורי קלוד לעסק שלי" (typed "מןרה") and "מחפש איש מקצוע
# שמתמחה בClaude" for hands-on setup in a business. A business owner paying for 1:1
# lessons or setup of an AI tool is a client too, and "Claude" was no AI term here.
# Note "בClaude": a Hebrew prefix letter is a word char, so \b fails - use lookarounds.
# Replayed over 30 days: the widening floors 1 more post (on Reddit).
CLIENT_ASK_RE = re.compile(
    r"(מחפש|מחפשת|מחפשים)\s+(מ[וןנ]רה|מדריך|מדריכה|יועץ|יועצת|מלווה|ליווי|מנטור|מנטורית)"
    r"|looking\s+for\s+(an?\s+)?(tutor|coach|mentor|consultant)\b"
    r"|(מחפש|מחפשת|מחפשים)\s+(מישהו|מישהי|מי\s+ש|מפתח|מתכנת|פרילנסר|מומחה|איש\s+מקצוע|חברה\s+ש|סטודיו)"
    r"|מי\s+(יודע|יודעת|יכול|יכולה|בונה|מפתח|עושה|מכיר|מכירה)\b"
    r"|(מישהו|מישהי)(\s*/\s*[יה])?\s+ש(יודע|יודעת|יודעים|יבנה|תבנה|בונה|מתמחה|יפתח|יכול|יכולה|עושה)"
    r"|צריכ?(ה|ים)?\s+(מישהו|מישהי|מפתח|מתכנת|מומחה|פרילנסר)"
    r"|looking\s+for\s+(someone|somebody|an?\s+(freelancer|developer|dev|engineer|expert|contractor|agency))"
    r"\s+(who|to|that|with)"
    r"|need\s+(someone|somebody|an?\s+(freelancer|developer|dev|engineer|expert))\s+(who|to|that)"
    r"|(anyone|someone)\s+(who\s+)?can\s+(build|develop|create|set\s+up|make)\b",
    re.IGNORECASE)
AI_BUILD_RE = re.compile(
    r"סוכן|סוכני|בוט|צ.?אט\s*בוט|אוטומצי|בינה\s+מלאכותית|\bAI\b|\bGPT|\bLLM|n8n|make\.com|zapier|\bRAG\b"
    r"|ראי[י]?ה\s+ממוחשבת|עיבוד\s+תמונ|זיהוי\s+(תמונ|פנים|אובייקט|כתב)|\bOCR\b|computer\s+vision"
    r"|image\s+processing|chat\s*bot|voice\s+(agent|bot|ai)|ai\s+agent|machine\s+learning|למידת\s+מכונה"
    # the AI tools business owners ask about by name (2026-11-24)
    r"|(?<![a-z])(claude|gemini|copilot)(?![a-z])|chat\s*gpt|קלוד|צ.?אט\s*ג.?י?פי?טי|ג.?מיני|קופיילוט",
    re.IGNORECASE)
CLIENT_ASK_SOURCES = {"facebook", "whatsapp", "telegram", "r", "discourse"}   # source roots
CLIENT_ASK_MAX_CHARS = 700
CLIENT_ASK_FLOOR = 6

# Discussion subreddits (r/ entries of INTENT_REQUIRED_SOURCES): ENGAGE_RE is too
# loose there - "project" and "contract" appear in every showcase and essay
# (2026-11-13: an "Agent Control Language" research post and a "your agent found
# the right contract" essay were pushed at 8). Require someone being SOUGHT or PAID.
HIRE_INTENT_RE = re.compile(
    r"\[hiring\]|\[task\]|\[paid\]|\bhiring\b|\bwe\s+are\s+hiring|\bpaid\s+(?:gig|project|task|work|role|position|opportunit)"
    r"|\bwill(?:ing)?\s+(?:to\s+)?pay\b|\bpaying\b|\bbudget\b|\bcompensation\b|\brate\s+is\b"
    r"|\$\s?\d|\d\s?(?:usd|eur|€|/h(?:r|our)?\b)"
    r"|looking\s+for\s+(?:a|an|someone|somebody|freelancers?|contractors?|developers?|devs?|engineers?"
    r"|consultants?|experts?|help\s+(?:with|building|to))\b"
    # "Looking for AI/ML engineer" (r/mljobs, no article) - 2026-12-01
    r"|looking\s+for\s+(?:an?\s+)?[\w/+.-]{1,20}\s+(?:engineer|developer|dev|freelancer|expert"
    r"|consultant|programmer|specialist)s?\b"
    # a business owner asking for hands: "I'm looking for some help/guidance" (2026-11-13)
    r"|looking\s+for\s+(?:some\s+)?(?:help|assistance)\b"
    r"|anyone\s+(?:willing|able|available)\s+to\s+(?:help|build|do|take|make)\b"
    r"|(?:need|seeking|searching\s+for)\s+(?:a|an|someone|somebody)\s+(?:who|to|with|[\w\s/-]{0,30}?"
    r"(?:developer|engineer|freelancer|expert|consultant|programmer|contractor))"
    r"|\b(?:freelance|contract|part[\s-]?time|hourly)\s+(?:role|position|job|gig|work|opportunit|developer|engineer)"
    r"|\boutsourc|\bdm\s+me\b"
    r"|(?:recommend|know)\s+(?:a|an|any|some(?:one|body)?)\s+[\w\s/-]{0,40}?(?:developer|engineer|freelancer"
    r"|expert|consultant|programmer|agency|studio|company)",
    re.IGNORECASE)

# STRONG domain terms = DOMAIN minus the weak catch-alls (\bAI\b matches "AI Art",
# "AI Video" etc. on gig boards). Used by the spam gate below.
_STRONG_EN = [
    r"computer\s+vision", r"\bOCR\b", r"image\s+processing", r"object\s+detection",
    r"machine\s+learning", r"deep\s+learning", r"neural\s+net", r"algorithm",
    r"segmentation", r"data\s+vi[sz]", r"visuali[sz]ation", r"\bLLM\b", r"\bRAG\b",
    r"face\s+recognition", r"video\s+analytics", r"anomaly\s+detection",
    r"document\s+(processing|intelligence|extraction)", r"point\s*cloud",
    r"automation\s+(agent|workflow|pipeline)", r"\bn8n\b", r"make\.com", r"zapier",
    # same additions as _DOMAIN_EN: these are strong enough to rescue a post from
    # SPAM_RE, since no design/typing gig says "YOLO" or "tesseract"
    r"\bYOLO\w*\b", r"opencv", r"roboflow", r"ultralytics", r"detectron",
    r"defect\s+detection", r"pose\s+estimation", r"tesseract", r"paddle\s*ocr",
    r"handwrit", r"invoice\s+(parsing|extraction|processing)",
]
STRONG_DOMAIN_RE = re.compile("|".join(_STRONG_EN + _DOMAIN_HE), re.IGNORECASE)

# Gig-board spam: pure design/typing/marketing/writing gigs that only matched the
# gate via a weak "AI ..." tag. Dropped unless a STRONG domain term also appears.
_SPAM = [
    r"logo\s+design", r"graphic\s+design", r"video\s+edit", r"video\s+production",
    r"copy\s*typing", r"data\s+entry", r"content\s+writ", r"article\s+writ",
    r"ghostwrit", r"social\s+media\s+(marketing|management|growth)",
    r"instagram|tiktok|youtube\s+shorts", r"\bSEO\b", r"link\s+building",
    r"voice\s*over", r"translat(e|ion|or)", r"proofread", r"resume|CV\s+writ",
    r"cold\s+call", r"telemarket", r"logo\b.*\bbrand", r"thumbnail",
]
SPAM_RE = re.compile("|".join(_SPAM), re.IGNORECASE)

# --- Precision gates (added 2026-07-11: keep FT jobs / seekers / volunteer asks
# / noise / partnerships out of the lead flow) ---------------------------------

# Full-time-only detector. FT_RE alone isn't enough - a post mentioning both
# "full-time" and "freelance" is flexible, so FLEX_RE acts as counter-signal.
FT_RE = re.compile(
    r"(משרה מלאה|היקף משרה:?\s*מלאה|full[\s-]?time|direct[\s_-]?hire"
    r"|Type:\s*full_time"
    # bulk-recruiting career ads (companies hiring for many salaried roles)
    r"|הזדמנויות קריירה|מגייס(ת|ים)? ל|we('|’)?re hiring|is hiring"
    r"|open (positions|roles)|הצטרפו לחברה)", re.IGNORECASE)
FLEX_RE = re.compile(
    r"(פרילנס|עצמאי|עצמאית|משרה חלקית|מיקור חוץ|לפרויקט|פרויקטלי"
    r"|freelanc|contract(or|\s+work|\s+role|\b)|part[\s-]?time|hourly|per\s+hour"
    # "Not a demo and not a proof of concept" (Wix, 2026-11-13) is the opposite
    r"|(?<!not )(?<!not a )(?:\bPOC\b|proof\s+of\s+concept)"
    r"|\bgig\b|one[\s-]off|Type:\s*(fixed|hourly)"
    r"|/hr\b|hrs?/w(ee)?k|hours?\s*(/|per|a)\s*w(ee)?k|weekends?\b)", re.IGNORECASE)

# The board's own job-type FIELD - "Employment type: Full-time" (LinkedIn),
# "Type: Full-Time" (jobicy / WWR / remotive / company boards) - is the
# employer's answer, so it beats FLEX words in the free-text description.
# 2026-11-13: a Wix "Senior AI Engineer" with "Employment type: Full-time"
# reached Telegram because its description said "not a proof of concept".
# A field that also lists part-time / freelance stays flexible.
FT_FIELD_RE = re.compile(
    r"(?im)(?:^|\|)[ \t]*(?:employment[ \t]+)?type:[ \t]*full[ \t_-]?time\b"
    r"(?![^\n|]{0,40}(?:part[\s_-]?time|freelanc))")

# A salaried job ad that never says "full-time" (2026-11-05: Evercam's "Product
# Engineer, ~130-person company" was pushed 3x at 8/10). Each pattern is one
# section of the employee-ad template; >= EMPLOYEE_AD_MIN distinct sections with
# no FLEX term -> gate_full_time. 30d replay: 4 of 98 leads >=6 hit it - both
# Evercam copies, one salaried "own what you build" role, and a weekend gig that
# the "hours/week" FLEX fix above now rescues.
EMPLOYEE_AD_RES = [re.compile(p, re.IGNORECASE) for p in (
    r"who\s+we\s+are|about\s+(us|the\s+(company|team|role))|אודות\s+החברה|על\s+החברה",
    r"what\s+you['’]?ll\s+(do|build|own|work\s+on)|(key\s+)?responsibilities|your\s+role"
    r"|in\s+this\s+role|תחומי\s+אחריות|מה\s+תעשו|תיאור\s+התפקיד",
    r"you\s+might\s+be\s+a\s+fit|what\s+we['’]?re\s+looking\s+for|requirements\s*:"
    r"|qualifications|nice[\s-]to[\s-]have|must[\s-]have|you\s+have\s*:"
    r"|דרישות(\s+התפקיד)?\s*:|יתרון\s+משמעותי"
    r"|נדרש(ת|ים)?\s+ניסיון|מה\s+נדרש|תואר\s+ראשון",
    r"benefits|perks|paid\s+time\s+off|\bPTO\b|health\s+(insurance|care)|401\(?k"
    r"|stock\s+options|equity\s+(package|grant)|annual\s+leave|vacation\s+days"
    r"|תנאים\s+סוציאליים|קרן\s+השתלמות",
    r"~?\d{2,5}[\s-]+(person|people|employee)s?\b|team\s+of\s+\d{2,}|\d{2,}\s+employees",
    r"salary|per\s+annum|/\s*year\b|per\s+year|[$€£]\s?\d{2,3}\s?k\b|שכר",
    r"level\s*:\s*(junior|mid|senior)"
    r"|\b(senior|staff|principal|lead)\s+\w+\s+(engineer|researcher|scientist)",
    # Hebrew recruiter ad, 2026-11-11: "לחברה מובילה באזור חיפה דרוש.ה מוביל/ת AI"
    # was pushed twice at 6. The gendered "דרוש.ה" / "מוביל/ת" is how salaried
    # Israeli job ads are written; a client wanting a freelancer writes "דרוש פרילנסר".
    r"לחברה\s+(מובילה|גדולה|ותיקה|בינלאומית|גלובלית)|(?<![א-ת])דרוש[./]ה(?![א-ת])"
    r"|(?<![א-ת])(מוביל|מפתח|מהנדס|ראש|מנהל|חוקר)/ת(?![א-ת])",
)]
EMPLOYEE_AD_MIN = 2


def employee_ad_hits(text: str) -> int:
    return sum(1 for r in EMPLOYEE_AD_RES if r.search(text or ""))


# The LLM's own words calling the role full-time ("relevant ... but is full-time
# and location-restricted") while it filled work_type='contract' and scored 7.
FT_CLAIM_RE = re.compile(
    r"\b(is|as|a|seems|appears|likely|probably)\s+(to\s+be\s+)?(a\s+)?"
    r"(salaried\s+|permanent\s+)?full[\s-]?time\b(?!\s+or\b)", re.IGNORECASE)

# Job-seekers (people offering themselves, not hiring).
# The "open to ... opportunities" / "[Hiring Me]" / "I need clients" variants were
# added after Reddit-search results showed seekers slipping past the plain
# "looking for a job" phrasings by inserting adjectives ("Looking for Full-time &
# Freelance Opportunities", "Open to Freelance & Part-Time Opportunities").
SEEKER_RE = re.compile(
    r"(אני מחפשת? עבודה|מחפשת? את ההזדמנות הבאה|מחפשת? משרה|מעוניין להשתלב"
    r"|קורות החיים שלי|קו\"ח שלי"
    r"|seeking\s+work|looking\s+for\s+(a\s+)?(job|position|role|referral|internship|opportunit)"
    r"|looking\s+for\s+[\w\s&/,-]{0,40}opportunit"
    r"|open\s+(to|for)\s+[\w\s&/,-]{0,40}opportunit"
    r"|available\s+for\s+(hire|work|freelance|projects|contract)"
    r"|my\s+resume|review\s+my\s+(cv|resume)|hire\s+me\b|\[hiring\s+me\]"
    r"|i\s+need\s+clients|need\s+clients\b"
    r"|refer\s+me|am\s+i\s+.{0,20}ready|\[for\s+hire\]"
    # Added 2026-08-08: a self-promo slipped through titled "Python Developer
    # Available - Bots, Automation & Custom Scripts", body "I'm a Python
    # developer currently looking to take on freelance work. I can help with:".
    # None of the phrasings above matched - "available" was not followed by
    # "for", and "looking to take on" is not "looking for".
    r"|\b(developer|engineer|programmer|freelancer|consultant|designer)s?\s+"
    r"available\b"
    r"|\bcurrently\s+available\b|\bavailable\s+(now|immediately|to\s+start)\b"
    r"|looking\s+to\s+(take\s+on|work\s+on|help|collaborate|partner|join)"
    r"|i\s+can\s+help\s+(you\s+)?with"
    r"|i\s*(?:'m|’m|\s+am)\s+a\s+[\w\s]{0,25}(developer|engineer|programmer"
    r"|data\s+scientist|freelancer|consultant)\b"
    r"|my\s+(services|rates|portfolio|skills)\b|services\s+i\s+offer"
    r"|open\s+to\s+work\b|\bfor\s+hire\b"
    # Hebrew equivalents
    # 2026-11-16: "אני מפתח מוצר ... ומחפש מישהו" is a founder DEVELOPING a
    # product (a client), not "I am a developer" - same spelling in Hebrew
    r"|אני\s+מפתח(?!\s+(מוצר|מערכת|אפליקצי|סטארט|מיזם|כלי|פלטפורמ|משחק|את\s))"
    r"|אני\s+מתכנת|זמין\s+לעבודה|מציע\s+שירותי"
    # added 2026-10-09 with WhatsApp ingestion: "מפתח פרילנסר זמין לפרויקטים ...
    # פנו אליי בפרטי" (a freelancer advertising himself) passed the gate as a lead
    # 2026-11-16: bare "פנו אליי / דברו איתי" removed - it is every CLIENT's call
    # to action too ("מחפש מפתח... פנו אליי בפרטי"); the ad above is still caught
    # by "זמין לפרויקטים"
    r"|(זמין|זמינה|פנוי|פנויה)\s+ל(פרויקטים|עבודה|פרילנס)"
    # "שמי טל כהן, מהנדס תוכנה ויועץ פיתוח" - the Hebrew self-introduction, which
    # is how Israeli freelancers open a self-promo. Slipped through as a 7/10
    # lead on the first facebook/search run.
    r"|שמי\s+[֐-׿\s]{2,20}(מהנדס|מפתח|מתכנת|יועץ|פרילנסר)"
    # 2026-11-16: both narrowed to the self-offer form. "דרוש מתכנת בעל ניסיון
    # בפיתוח" is a client's requirement, and "CRM לניהול לקוחות חדשים" a project.
    r"|(אני|הנני|שמי)[^.\n]{0,60}בעלת?\s+ניסיון\s+ב(פיתוח|תכנות)"
    r"|מחפש\s+פרויקטים"
    r"|(מקבל|מקבלת|מקבלים|פנוי\s+ל|פנויה\s+ל|פתוח\s+ל|פתוחה\s+ל)\s*לקוחות\s+חדשים"
    # 2026-11-11, both pushed from WhatsApp at 6: "אני כרגע מחפש לקוחות עם עסק
    # קיים" (a freelancer's ad) and "רוצה לשתף אתכם בפרויקט ... שסיימנו לאחרונה"
    # (a studio showing off its own work)
    r"|מחפש(ת|ים)?\s+לקוחות|רוצ(ה|ים)\s+לשתף\s+אתכם\s+בפרויקט|שסיימנו\s+לאחרונה"
    # 2026-11-13, pushed from r/freelances_forhire: "I'm a 24F recent engineering
    # grad ... I'm looking for remote work" and a bare "Open for freelancing"
    r"|looking\s+for\s+(?:(?:remote|freelance|part[\s-]?time|full[\s-]?time|new|some|paid)\s+){0,3}"
    r"(?:work|gigs?|clients|projects)\b"
    r"|i\s*(?:'m|’m|\s+am)\s+(?:a\s+)?(?:\d{2}\s*[mf]\b|recent\s|fresh\s)"
    r"|open\s+(?:to|for)\s+(?:freelanc|work\b|new\s+projects|projects|commissions|gigs)"
    # 2026-12-01 audit: 13 of 17 pushed self-offers in 30 days slipped past the
    # rules above. "Available for small Python, Excel & PDF automation" (a title,
    # r/PythonJobs) put words between "for" and the noun; r/PythonJobs tags write
    # "[ForHire]" with no space; "I am taking up a few short-term freelance
    # assignments"; "20F looking for freelancing"; "Looking for a freelance AI
    # project"; "I can review the scope and provide a fixed quote".
    r"|(?:^|\n)[ \t]*available\s+for\b"
    r"|i\s*(?:'m|’m|\s+am)\s+(?:currently\s+|now\s+)?available\s+(?:for\s+(?:new\s+|freelance\s+|remote\s+)?"
    r"(?:work|projects?|freelance|hire|gigs?|contracts?|clients)|to\s+(?:take|work|help|start))"
    r"|\[\s*for\s*hire\s*\]|\(\s*for\s*hire\s*\)"
    r"|(?:i\s*(?:'m|’m|\s+am)|currently|now)\s+taking\s+(?:up|on)\s+(?:[\w-]+\s+){0,4}"
    r"(?:assignments|projects|clients|work|gigs|tasks)\b"
    r"|\b\d{2}\s*[mf]\s+(?:looking|seeking|available)\b"
    r"|looking\s+for\s+freelancing\b"
    r"|looking\s+for\s+(?:a\s+|some\s+)?(?:freelance|remote|part[\s-]?time|new|paid|small)\s+"
    r"(?:[\w-]+\s+){0,2}(?:projects?|gigs?|opportunit\w*|clients)\b"
    r"|i\s+(?:can|will|'ll)\s+[\w\s]{0,30}provide\s+a\s+(?:fixed\s+)?(?:quote|estimate)"
    r"|מחפש(?:ת)?\s+את\s+האתגר)",
    re.IGNORECASE)

# Vendor / product promos (2026-12-01): "בנינו מחברת מעבדה משולבת AI ... גרסת הבטא
# עלתה ... למצטרפים הראשונים 3 חודשים חינם" was pushed at 9/10 as a "POC" ask; ~15
# such launches and showcases were pushed in 30 days. prefilter skips this when
# the post also asks for a person (CLIENT_ASK_RE) or names money.
PROMO_RE = re.compile(
    r"\bwe\s+(?:just\s+)?(?:built|launched|created|released)\b"
    r"|\bi\s+(?:just\s+)?(?:built|launched|released)\s+(?:a|an|my|this)\b"
    r"|\b(?:now\s+)?in\s+(?:open\s+|public\s+)?beta\b|\bbeta\s+(?:is\s+)?(?:live|launch|testers?|users?)\b"
    r"|\bfree\s+trial\b|\bearly\s+(?:adopters?|access)\b|\btry\s+it\s+(?:out|free|now|here)\b"
    r"|\b(?:would\s+love|happy\s+to\s+get|looking\s+for)\s+(?:your\s+|some\s+)?feedback\b"
    r"|\bfeedback\s+(?:is\s+)?(?:welcome|appreciated)\b|\bproduct\s*hunt\b"
    r"|(?<![א-ת])(?:בנינו|השקנו|פיתחנו)(?![א-ת])|גרסת\s+ה?בטא|בטא\s+פתוחה|למצטרפים\s+הראשונים"
    r"|חודש(?:ים)?\s+(?:ב)?חינם|תקופת\s+ניסיון|מוזמנים\s+לנסות|(?:אשמח|נשמח)\s+ל(?:פידבק|משוב)"
    r"|הפידבק\s+שלכם|(?:בניתי|פיתחתי)\s+(?:כלי|אפליקצי|מערכת|תוסף|בוט|סוכן|פלטפורמ|אתר)",
    re.IGNORECASE)
# What lets a promo-looking post through: an amount of money paid for work. Not
# the bare word "budget" - the launch above said "לא מתאים לתקציב של סטודנטים".
PROMO_PAY_RE = re.compile(
    r"\b(?:will(?:ing)?\s+to\s+)?pay(?:ing)?\b|\d+\s*(?:₪|ש\"ח|ש״ח|שח|nis|usd|eur|\$|€)"
    r"|[₪$€£]\s?\d|/\s*h(?:ou)?r\b|per\s+hour|לשעה|שעתי|בתשלום|אשלם|נשלם",
    re.IGNORECASE)

# Unpaid community / volunteer / data-collection / survey asks
COMMUNITY_RE = re.compile(
    # "נשמח לעזרה" alone also ends paying clients' posts (2026-11-16) - it now
    # needs the volunteer task after it
    r"(מתנדב|בהתנדבות|תיוג קהילתי|איסוף ה?דאטה|נשמח לעזרה\s+ב(תיוג|איסוף|מילוי|הפצ)|אוספים תמונות"
    r"|volunteer|data\s+collection\s+(effort|project|initiative)"
    r"|fill\s+(out|in|up)\s+(this|the)\s+(survey|form|questionnaire)"
    r"|ענו על השאלון|שאלון קצר|open[\s-]source\s+contribut|contribute\s+to\s+our"
    r"|help\s+us\s+(collect|label|annotate|compare))", re.IGNORECASE)

# Group admin/welcome posts, courses, workshops, events, self-improvement ads
NOISE_RE = re.compile(
    r"(ברוכים הבאים|הצטרפו לקבוצ|קבוצת הטלגרם|בואו ללמוד|(?<![א-ת])קורס(?![א-ת])"
    r"|סדנה|סדנת|מכללה"
    r"|הרשמה ל|וובינר|מיטאפ|(?<![א-ת])כנס(?![א-ת])|מפגש קהילת"
    # 2026-11-11: a free Zoom, a talk and a video promo were pushed from WhatsApp
    r"|לייב\s+זום|זום\s+חינמי|פה\s+נרשמים|להיכנס\s+לסרטון|לצפייה\s+בסרטון|אני\s+מרצה"
    r"|masterclass|webinar|meetup|workshop\s+(on|for)|register\s+now|enroll"
    r"|free\s+course|bootcamp|interview\s+prep|career\s+guidance|coaching)",
    re.IGNORECASE)
# A client saying what it is NOT ("לא קורס אינטרנטי ולא סילבוס", "not a course") is
# blanked before NOISE_RE: that phrasing killed a paying "set up Claude in my business"
# ask as a course ad (2026-11-24).
NEGATED_NOISE_RE = re.compile(
    r"(?<![א-ת])(ו?לא|בלי|ללא)\s+(עוד\s+)?(קורס|סדנה|סדנת|וובינר)(?![א-ת])"
    r"|\b(not|no|without|rather\s+than|instead\s+of)\s+(an?\s+|another\s+)?(online\s+)?"
    r"(course|webinar|bootcamp|masterclass)s?\b",
    re.IGNORECASE)

# Partnership / co-founder / equity-only asks -> separate low-priority bucket
PARTNER_RE = re.compile(
    # שות[פף]: the singular ends in a FINAL pe, which "שותפ" never matched (2026-11-16)
    r"(שות[פף](ה|ים)? טכנולוגי|מחפש(ת|ים)? שות[פף]|co[\s-]?founder|founding\s+partner"
    r"|equity[\s-]only|תמורת אחוזים|אחוזים מהמיזם|שותפות במיזם"
    r"|CTO\s*/|/\s*שות[פף])", re.IGNORECASE)
# "אין תקציב" is the opposite of a budget signal
NO_BUDGET_RE = re.compile(r"(אין|ללא|בלי)\s+תקציב|no\s+budget", re.IGNORECASE)
# ...unless real money is on the table
BUDGET_SIGNAL_RE = re.compile(
    r"(₪|\$|€|£|תקציב|budget|\d+\s*(ש\"ח|שח|nis|usd|eur)|/hr\b|per\s+hour|שעתי)",
    re.IGNORECASE)

# --- Location gate: the engineer is in Israel and works remote or in Israel. A
# posting locked to a specific OTHER country/region (with no Israel / worldwide /
# remote-anywhere option) is not accessible, so it's gated out. LOCATION_OK_RE is
# a counter-signal: if the post also welcomes Israel / worldwide / EMEA / anywhere,
# it survives (e.g. A.Team's "Americas, Europe, or Israel"). ---
LOCATION_BLOCK_RE = re.compile(
    r"(United States only|U\.?S\.?A?\.? ?only|US[- ]only|US[- ]based only"
    r"|must be (located|based|residing) in (the )?(US|U\.S\.|USA|United States)"
    r"|authoriz(ed|ation) to work in (the )?(US|United States)"
    r"|US work authorization|must be (a\s+)?US citizen|US citizen(ship)? (required|only)"
    # US staffing ads phrase it as an eligibility list rather than a sentence:
    # "( Must be US Citizen or Green Card )", "USC/GC only", "no C2C, GC/USC"
    r"|(US )?citizens?(hip)? or green[\s-]?card|green[\s-]?card (holder|only)"
    r"|\bUSC\s*/\s*GC\b|\bGC\s*/\s*USC\b"
    r"|US residents? only|united_states_only"
    r"|(LATAM|Latin America) only|latam_only|based in LATAM"
    r"|(India|Canada|United Kingdom|U\.?K\.?|Germany|France|Poland|Ukraine|Brazil"
    r"|Mexico|Argentina|Australia|Singapore|Philippines) ?[- ]?only)", re.I)
LOCATION_OK_RE = re.compile(
    r"(israel|ישראל|\bIL\b|worldwide|world[- ]wide|anywhere|global(ly)?|any location"
    r"|remote.{0,25}(anywhere|worldwide|global)|\bEMEA\b|europe.{0,20}israel)", re.I)

# Boards that make Or pay to register before he can apply (X-Place, 2026-11-05;
# remoteok/himalayas/Freelancer.com were dropped for the same reason earlier).
PAID_BOARD_SOURCES = {"xplace"}
PAID_BOARD_RE = re.compile(r"xplace\.co(m|\.il)", re.IGNORECASE)

# AI-training / model-evaluation talent pools (Mercor, micro1, DataAnnotation,
# Outlier, Alignerr, Mindrift...). Measured 2026-11-08: 48 of the 112 leads
# scored >=6 in 30 days were the SAME few pools reposted by referral hunters
# across subreddits. They are real paid work, but you apply ONCE to the pool,
# not per post - so reposts are gated and Or joins the pools directly (see
# PROJECT_STATUS.md). The pools' own fetchers (mercor, braintrust) still pass:
# those are original listings with an apply button.
AI_TRAINING_SOURCES_OK = {"mercor", "braintrust"}
AI_TRAINING_RE = re.compile(
    r"\b(mercor|micro1|alignerr|outlier(\.ai|\s+ai\b)|data\s*annotation\s*tech|"
    r"dataannotation|mindrift|ai\s+gig\s+scout|evallabs|elitebrain|superannotate)\b"
    r"|\bai[\s-]+(train(ing|er)s?|evaluat(or|ion)s?)\b(?!\s+(pipeline|infrastructure|cluster|code\b))"
    r"|\bai[\s-]+code\s+(evaluation|review)"
    r"|\bevaluat\w+[^.\n]{0,60}\bai[\s-]+(generated|written)\b"
    r"|\bfrontier\s+ai\s+(labs?|models?)\b"
    # a digest of several rated roles ("$35/hr for visual reasoning, $20-$50/hr for
    # accounting...") is an AI-training aggregator, not one client (Or: offtopic, 12-02)
    r"|\$\d+[^\n$]{0,12}/\s*h(ou)?r\s+for\b[^\n]{0,80}\$\d+",
    re.IGNORECASE)

# Sources whose listings are full-time by default (career boards) - a post there
# must show a FLEX signal to survive.
FT_DEFAULT_SOURCES = {"companies"}

# Sources whose content is already keyword-targeted upstream
# (Upwork/Wellfound alerts come from saved searches you defined).
GATE_BYPASS_SOURCES = {"upwork", "wellfound"}

# Broad job boards where every listing is a job: require a DOMAIN keyword match
# (not just an engagement word) so generic remote roles don't flood the pipeline.
# remoteok + himalayas dropped 2026-08-08: both gate applying behind a paid
# plan, so a lead there costs money to act on - same reasoning as Freelancer.com.
# arbeitnow (2026-10-21 funnel): 17k fetched, ~880 scored, 2 pushed - a broad
# German board where the loose DOMAIN_RE ("AI", "data") matches everything. It
# must hit a STRONG term (CV/OCR/ML/...) in its HEADER to cost a scoring call:
# 30d replay = 95 of 2,565 survive, incl. the Document Intelligence winner.
# jobspresso since 2026-12-13: 195 scored, 1 >=6; header-only skips 151, loses none
STRONG_DOMAIN_SOURCES = {"arbeitnow", "mercor", "jobspresso"}   # mercor: every listing says "AI"

DOMAIN_REQUIRED_SOURCES = {"weworkremotely", "remotive",
                           "arbeitnow", "workingnomads", "aijobs",
                           "telegram", "braintrust", "jobspresso", "companies",
                           "jobicy", "linkedin"}

# Discussion communities (not job boards): every post matches DOMAIN, so also
# require hiring intent (an ENGAGE term) to become a candidate.
# NOTE: this set is matched on the FULL source label (unlike the root-keyed sets
# above), which is what lets us gate Reddit per-subreddit.
INTENT_REQUIRED_SOURCES = {"r/computervision", "r/MachineLearningJobs",
                           "r/DataScienceJobs", "r/BigDataJobs",
                           "r/hiring", "r/AI_Agents", "r/n8n", "r/automation",
                           "r/deeplearning", "r/LocalLLaMA", "r/search",
                           "facebook/Machine & Deep Learning Israel",
                           "facebook/ML & Data Science Jobs Israel",
                           # forum categories that mix staff jobs, self-offers and
                           # how-to threads in with client asks (2026-12-08); the
                           # client-ask categories (make-hire, n8n-jobs, opencv)
                           # use the loose gate
                           "discourse/pytorch", "discourse/ros", "discourse/imagesc",
                           "discourse/bubble", "discourse/n8n-build"}

# Same rule as above, but keyed on the source ROOT, for sources whose label carries
# a dynamic suffix. whatsapp/<group> messages are chat: nearly every one mentions a
# tech word, so a post needs a domain term AND a hiring-intent term to pass.
# "r" since 2026-12-01: subs outside INTENT_REQUIRED_SOURCES (r/PythonJobs,
# r/forhire, r/freelances_forhire) passed on a bare "freelance" - which every
# self-offer there says. 30d replay of the 160 leads >=6: it dropped showcases,
# scam KYC asks and template posts, and one real ask whose "Looking for AI/ML
# engineer" HIRE_INTENT_RE now covers.
# "telegram" since 2026-12-13: on DOMAIN-or-ENGAGE it sent ~32 posts a day to the
# LLM (channel news, tutorials, crypto calls) for 6 scores >=6 in 1,700, none
# rated good. Requiring both skips 1,323 of the 1,700; the two >=6 it drops were
# a self-promo and a news post. _ENGAGE_RU keeps Russian hire asks ("Ищем AI-...").
INTENT_REQUIRED_ROOTS = {"whatsapp", "r", "telegram"}

# Domain QUESTIONS in group chat ("anyone know how to OCR Hebrew invoices?") are a
# second kind of lead: Or answers in the group or by DM, and the asker becomes a
# client. For these roots a STRONG domain term + a question marker -> verdict
# 'question' (scored by scorer.score_question, pushed as ❓). Learner asks
# (courses, homework, "how do I start") stay offtopic - those people don't pay.
# A job-board card or a salaried-role ad in a WhatsApp group (secrethunter bot
# cards: "Role | Company City date ㅤ skills ㅤ Junior/Mid/Senior ㅤ link"; LogOn
# ads: "דרוש/ה ... לתפקיד"). Without a FLEX term these are full-time - and an
# in-domain one is an outbound prospect, not a question (2026-10-20).
WA_JOB_CARD_RE = re.compile(
    r"(secrethunter\.io/jobz/|hiremetech\.com/job/|Level:\s*(Junior|Mid|Senior)"
    r"|ㅤ\s*(Junior|Mid|Senior|Techlead|Teamleader|Student)\b"
    r"|דרוש/ה|לתפקיד|למשרה|למשרת"
    # an employer recruiting staff: "מחפשים עבודה? ... תעבירו לי קורות חיים" (one
    # twodo hiring PMs, pushed at 7 on 2026-12-01)
    r"|(?<![א-ת])מחפש(?:ים|ות)?\s+עבודה\s*\?"
    r"|(?:שלח|שלחו|תשלחו|העבירו|תעבירו|להעביר|לשלוח|מוזמנים\s+לשלוח)\s+(?:לי\s+|אלי\s+|אליי\s+)?(?:את\s+)?"
    r"(?:קורות\s+(?:ה)?חיים|קו\"ח|קו״ח|cv\b))", re.IGNORECASE)

QUESTION_ROOTS = {"whatsapp"}
QUESTION_RE = re.compile(
    r"(\?|anyone\s+(know|tried|used|familiar|recommend)|does\s+anyone|has\s+anyone"
    r"|how\s+(do|can|would|should)\s+(i|we|you)|any\s+(recommendation|suggestion|idea|tips?)s?"
    r"|recommend|what'?s\s+the\s+best|best\s+(way|tool|model|library)|struggling\s+with"
    r"|stuck\s+(on|with)|need\s+(help|advice)|help\s+with"
    r"|מישהו\s+(יודע|מכיר|ניסה|עבד|עשה)|יש\s+למישהו|מכירים|ממליצים|המלצה|המלצות"
    r"|(?<![א-ת])איך(?![א-ת])|מה\s+הדרך|מה\s+הכי\s+טוב|צריך\s+עזרה|עזרה\s+ב|נתקעתי|שאלה)",
    re.IGNORECASE)
LEARNER_RE = re.compile(
    r"(course|tutorial|beginner|learn(ing)?\s+(path|resources)|how\s+to\s+(start|learn|get\s+into)"
    r"|homework|assignment|thesis|exam|syllabus|internship|interview"
    r"|(?<![א-ת])קורס|ללמוד|למתחילים|תואר|מבחן|עבודת\s+סמינר|התמחות|ראיון)",
    re.IGNORECASE)
# Announcements that merely contain a '?' (2026-11-04: all 17 'question' verdicts
# so far were these - hiring ads, webinar/meetup promos, articles, a lecturer's
# self-promo, a riddle - and 4 were pushed at 7-8). A real question is short and
# asks; an announcement invites you to register, apply or read more.
QUESTION_BLOCK_RE = re.compile(
    r"(webinar|zoom|meetup|workshop|register|sign\s*up|join\s+(us|our)|we'?re\s+hiring"
    r"|years\s+of\s+experience|press\s+release|hybrid"
    r"|הרשמה|להירשם|נרשמים|הירשמו|הצטרפו|להצטרף|מפגש|לייב|זום|וובינר|הרצאה|מרצה|כנס|סדנה"
    r"|לכתבה|כתבה|לפרטים|דרוש|משרה|משרות|מגייס|גיוס|דרישות|שנות\s+ניסיון|היברידי|חידה)"
    # a reply inside a running chat ("תודה, אז זו בעצם בעיה עם כל wf engine...?") has
    # already been answered by someone else (Or: offtopic, 12-03)
    r"|^\s*(תודה|תנקס|thanks|thank\s+you|thx)\b",
    re.IGNORECASE)
QUESTION_MAX_CHARS = 600     # prose (URLs stripped); longer reads as an announcement

# Fuzzy-dedup: posts >= this similar (0-100) within 7 days are duplicates.
DEDUP_SIMILARITY = 90

# --- Budget floor -------------------------------------------------------------
# The user will not work for scraps. Two different floors, because the SAME
# number means opposite things: $50/hour is a fine rate, $50 for a whole project
# is not. Anything quoted in another currency is converted first - gig boards are
# full of INR/PHP postings whose numbers look large and are worth very little.
#
# A lead is only gated when a budget was actually found AND it is clearly below
# the floor. No budget mentioned => not gated; plenty of good direct-approach
# posts name no number at all.
MIN_BUDGET_USD = float(env("MIN_BUDGET_USD", "50"))    # fixed-price / total
MIN_HOURLY_USD = float(env("MIN_HOURLY_USD", "25"))    # per-hour rate
TARGET_HOURLY_USD = float(env("TARGET_HOURLY_USD", "80"))  # what "good" looks like

# Static rates to USD. Deliberately not a live FX API: this is a coarse
# threshold, the project must stay free, and a rate moving 10% never flips a
# $20 gig into an $80 one. Refresh occasionally if a currency drifts badly.
FX_TO_USD = {
    "usd": 1.0, "eur": 1.08, "gbp": 1.27, "ils": 0.27, "inr": 0.012,
    "aud": 0.65, "cad": 0.73, "php": 0.017, "pkr": 0.0036, "bdt": 0.0085,
    "brl": 0.18, "zar": 0.054, "mxn": 0.05, "rub": 0.011, "uah": 0.024,
    "try": 0.029, "pln": 0.25, "sek": 0.095, "nok": 0.093, "dkk": 0.145,
    "chf": 1.12, "jpy": 0.0067, "cny": 0.14, "sgd": 0.74, "aed": 0.27,
    "egp": 0.021, "ngn": 0.00065, "kes": 0.0077, "lkr": 0.0033, "vnd": 0.00004,
    "idr": 0.000062, "thb": 0.028, "myr": 0.22, "nzd": 0.60,
}

# Symbol / word -> currency code. Order matters when scanning: the longer,
# more specific tokens must be tried before bare symbols.
CURRENCY_TOKENS = [
    (r"₪|ש\"ח|שח|\bNIS\b|\bILS\b", "ils"),
    (r"₹|\bRs\.?\b|\bINR\b", "inr"),
    (r"\bAUD\b|\bA\$", "aud"), (r"\bCAD\b|\bC\$", "cad"),
    (r"\bNZD\b", "nzd"), (r"\bSGD\b", "sgd"), (r"\bAED\b", "aed"),
    (r"\bPHP\b|\b₱", "php"), (r"\bPKR\b", "pkr"), (r"\bBDT\b|\b৳", "bdt"),
    (r"\bBRL\b|\bR\$", "brl"), (r"\bZAR\b", "zar"), (r"\bMXN\b", "mxn"),
    (r"₽|\bRUB\b", "rub"), (r"\bUAH\b|₴", "uah"), (r"\bTRY\b|₺", "try"),
    (r"\bPLN\b|\bzł", "pln"), (r"\bSEK\b", "sek"), (r"\bCHF\b", "chf"),
    (r"¥|\bJPY\b|\bCNY\b|\bRMB\b", "jpy"),
    (r"€|\bEUR\b", "eur"), (r"£|\bGBP\b", "gbp"),
    (r"\$|\bUSD\b", "usd"),
]

# "per hour" in the languages this pipeline sees
HOURLY_RE = re.compile(
    r"(/\s*(hr|hour)\b|per\s+hour|hourly|an\s+hour|a[n]?\s*/\s*hr\b"
    r"|לשעה|בשעה|שעתי)", re.IGNORECASE)

# --- Staleness ---------------------------------------------------------------
# A filled gig is worth nothing, and the user rejected leads that were expired or
# closed. Two independent checks, because they catch different things:
#   * MAX_LEAD_AGE_DAYS   - the post is simply too old to still be open. Applied
#     when a real post date is known. 45 days is deliberately generous: Reddit
#     and Facebook posts stay live and answerable far longer than a job board ad.
#   * CLOSED_RE (email_fetcher) - the posting itself says it stopped accepting
#     applications, which age alone never reveals.
# A date written INSIDE the post body ("March 31, 2024" on a Facebook post) is
# parsed by STALE_DATE_RE, because Facebook gives the fetcher no post date at
# all - measured: a 2-year-old OCR gig scored 7 and reached the user's table.
MAX_LEAD_AGE_DAYS = int(env("MAX_LEAD_AGE_DAYS", "45"))
# Never PUSH a lead older than this, whatever it scored: Or got 2020 Facebook
# posts on Telegram (2026-10-23). Older ones still land in the DB/table.
PUSH_MAX_AGE_DAYS = int(env("PUSH_MAX_AGE_DAYS", "21"))
# DuckDuckGo date filter for facebook/search: d / w / m / y, or "" for any time
FBSEARCH_DATE_FILTER = env("FBSEARCH_DATE_FILTER", "m")
STALE_DATE_RE = re.compile(
    # Abbreviated forms matter: search-index results render Facebook dates as
    # "Mar 7, 2022", and a full-month-only pattern let a 2022 post through as
    # fresh (measured 2026-08-09 on a facebook/search lead).
    r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"(?:uary|ruary|ch|il|e|y|ust|tember|ober|ember)?\.?"
    r"\s+(\d{1,2}),?\s+(20\d{2})\b", re.I)
