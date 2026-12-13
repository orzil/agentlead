# Scoring, the author check, feedback and the gate audit

Moved verbatim from CLAUDE.md on 2026-12-13.

**Scoring is a hybrid** (`scorer.py`). With `GEMINI_RESERVE_FOR_PITCH=1` (the default) the
order is **local Ollama** (`qwen2.5:7b`) first, then Gemini, then OpenRouter/Groq/Cerebras; on a
cloud runner Ollama is refused at once, so the cloud order is Gemini, then the providers. Measured 2026-08-06: that quota is ~20 requests/day
on Or's key and behaves project-wide, so Ollama does most of the volume. An Ollama error other than a refused connection pauses it 10 min only:
until 2026-12-04 one 500 switched it off for the life of `fb_bell` and the home loop, and
Facebook leads were stored unscored once OpenRouter's daily limit ran out. A per-day 429 short-
circuits rather than retrying — retrying it cost ~70s per lead and never succeeded.
`score_lead` ends with deterministic guards, because the 7B model does not follow nuanced
rules: `enforce_full_time` and `enforce_advice` cap scores, and `enforce_client_ask` floors a
short direct-channel "who can build me an AI agent/bot/CV thing" ask at 6 (2026-11-21). Or's
one-line Facebook example had scored 2 for "no budget, vague scope". Since 2026-11-24 that
includes a business owner paying for 1:1 lessons or setup of an AI tool ("מורה פרטי לקלוד",
"Claude expert to implement it in my business"); Or wants those. A Hebrew prefix glued to a
Latin word ("בClaude") defeats `\b`, so use lookarounds there.
**Before any push, `confirm_client` asks one narrow question** (2026-12-01): is the author a
buyer, employer, seller or other, and is the work engineering. Gemini first (a handful of
calls a day), then OpenRouter, then Ollama; seller caps at 2, employer/other at 4,
non-engineering buyer at 3, and no answer leaves the score alone. Its first week it cut
pushes from 6.9 to 2.7 a day; ~44 of 50 caps were right and ~5 were real leads, so three
deterministic overrides follow the answer (2026-12-08): a hiring title with
freelance/contract/part-time is a buyer, a "lacking a supplier" post is a buyer, and a bell
snippet with a visible ask is not capped as a seller. **A drop in pushes after this check is
mostly garbage removed, not leads lost. Do not loosen it globally.** The 7B scorer had pushed
~17 self-offers, ~15 product launches and ~7 non-engineering jobs in 30 days despite the
rubric. There is no freshness bonus any more, only the age penalty.

## Feedback: one tap from the phone

Every lead/question push carries verdict buttons (good / applied / seeker / promo /
job-fulltime / not relevant); `callback_data` is `v:<word>:<url_hash prefix>`, so a lead
pushed by the cloud resolves in the home DB after `cloud_sync`. Or can also reply to a push
with one word (`good` / `applied` / `fulltime` / `old` / `spam` / `seeker` / `promo` /
`lowpay`), or `less`/`more` to retune the push threshold live. `feedback.py` maps a reply
back via the `lead_messages` table (which is why `notifier._send_raw` returns a
**message_id**, not a bool), records the verdict, and appends to `eval_cases.json`
(gitignored: it holds lead text). **`feedback` runs in the HOME loop**: Telegram gives each
update to one poller, and until 2026-12-01 that was the cloud, whose DB does not know the
home-pushed messages, so zero verdicts were ever recorded. `leadagent.yml` skips it while
the home heartbeat is fresh. **`test_gate.py` runs
those cases plus the built-in ones — run it after touching any gate rule.** It
tests both directions on purpose: a gate that rejects everything would score
100% on rejections alone.

## What the gate audit found (2026-08-10)

`audit_gate.py` re-scored 2,271 recent rejections blind to the gate's verdict —
the first real accuracy number this project has had:

| gate | checked | false negatives |
|---|---:|---:|
| `full_time` | 1,190 | **0.0%** |
| `offtopic` | 701 | **2.0%** ← the only real over-killer |
| everything else | ~380 | 0–4% |

So the gate is honest, and `offtopic` is where recall is lost — its keyword lists
are the thing to widen when leads seem thin (it missed YOLO/OpenCV until
2026-08-09). 14 leads were resurrected. Re-run the audit after changing gate
rules rather than guessing.

**Ollama context (2026-12-13).** Every Ollama call passes `num_ctx=config.OLLAMA_NUM_CTX` (8192). The default 4096 silently truncated long Hebrew posts; keep one value everywhere so Ollama does not reload the model between callers.
