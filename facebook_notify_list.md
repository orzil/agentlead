# Facebook groups: turn on notifications (one-time, by hand)

Written 2026-11-16. Nothing reads Israeli Facebook groups in real time: logged-out
scraping is blocked from the cloud, and the search-index fallback is days late. The one
ban-safe real-time route is Facebook's own notification mail, which the agent already
reads from Gmail every 5 minutes. In 60 days the inbox received **zero** group-post
mails, so this has never been switched on.

**Update 2026-11-21: the mail route does not deliver.** 4 days after Or set "All posts"
and email "All", 0 group-post mails arrived. The candidate route now is the phone's
push notifications (see `PROJECT_STATUS.md` 2026-11-21). The ranked list below is
what any route should cover.

## Or's own groups, ranked (read from facebook.com/groups/joins, 2026-11-21)

74 joined + 4 pending. 31 are relevant; the rest are unrelated to work.

**2026-11-22: all 30 joined ones are set to "All posts"** (in-app; 21 were still on
Highlights). Push stays "Highlights" on every group: the desktop dialog offers push only as
Highlights or Off.

**A. Work is posted here (freelance and "דרושים").**
`1027511938680919` דרושים בתחום Ai בינה מלאכותית (Or's voice-agent example came from
here), `1129872654348077` דרושים פרילנסרים וטאלנטים בדיגיטל, `367262456327` Israel
Freelance Developers, `freelancersnetworkingIL` Freelancers Networking - Israel,
`458346604817578` דרושים - עבודות פרילנסרים, `1502756793303704` מתכנתים פרילנסרים,
`freelance.hightech` פרילנסרים בהייטק, `197859277728196` משרות פרילאנסר/שכיר ב-Remote,
`216499291720732` Outsourced Software Development Projects & Freelancing Work (global),
`1920854911477422` דרושים מתכנתים ואנשי פיתוח.

**B. Israeli AI and automation communities (business owners ask "who can build a bot").**
`cladue` קלוד - הקהילה הישראלית, `1266824747259615` AI Agents Israel, `automationisrael`
הכול על אוטומציות AI, `482067651607538` אופק עסקי - אוטומציה ובינה מלאכותית, `israelaiorg`
ארגון ה-AI הישראלי, `aichatgptisrael` חושבים AI, `397858149784670` בינה מלאכותית בגובה
העיניים, `1958696927869936` ai4all, `supertool` Supertools, `ai.israel.official` (pending).
`670451298474859` (2026-11-24) is almost certainly `cladue`'s numeric id: Or's screenshot shows
it already on "All posts", and the two Claude asks he wanted from it sat inside a 4-post
`cladue` bundle the bell reader read only the newest post of (fixed, see `PROJECT_STATUS.md`).

**C. Founders and agency owners.**
`223303087850326` המשבשים, `startupforstartup` Startup for Startup,
`startups.investors.entrepreneurs.mentors.founders` (global), `datin1` GoHighLevel agency
owners (global, outsource automation), `1057648599597645` AI Automation Community USA.

**D. CV / ML practitioner groups (rare asks, but in the core niche).**
`1831991027038183` Computer Vision Israel, `cvonly`, `computervisionandimageprocessing`,
`ComputerVisionGroup`, `MDLI1`, `DataScienceIsrael`.

Left out on purpose: full-time boards (`Software.Developers.Israel`, `720332212292765`,
`israel.hightech`, `289504808119115`, `ml.jobs.il`, `1561775530783547`, `aimlpljobs`,
`datasciencejob`), plus AI trading bots (`aiautomationexperts`), general ML chat and CS
puzzles.

**On this file's list but Or is not a member** (joining is his call): זירת פרילנסרים
`279218118861800`, `developersmeetstartups`, `n8nil`, `320942198348539`, `262663949723327`,
`557735016862777`, `776851981391261`, `jobsFor.High.tech`, `appsentrepreneur`,
`yazamutIsrael`, `506523693145809`, `7588730134550590`, `drushimboneiatarim`,
`high.tech.part.time.jobs.israel`.

## Step 1 — account setting (once)

Facebook → Settings & privacy → Settings → Notifications → **Email** →
choose **"All notifications, except the ones you unsubscribe from"**, and under
Notifications → **Groups** make sure **Email** is on.

Without this, per-group settings below only produce in-app notifications.

## Step 2 — per group

Open each link → (join if needed) → bell / "Manage notifications" → **All posts**.
Gmail files these under Social; that is fine, the agent reads the whole inbox.

### Tier A — clients post work here (do these first)

| # | Group | Link |
|---|---|---|
| 1 | the group you named (Claude / SaaS build requests) | https://www.facebook.com/groups/cladue |
| 2 | פרילנסרים בהייטק | https://www.facebook.com/groups/freelance.hightech |
| 3 | דרושים - עבודות פרילנסרים (private) | https://www.facebook.com/groups/458346604817578 |
| 4 | מתכנתים פרילנסרים (private) | https://www.facebook.com/groups/1502756793303704 |
| 5 | דרושים פרילנסרים וטאלנטים בדיגיטל | https://www.facebook.com/groups/1129872654348077 |
| 6 | זירת פרילנסרים | https://www.facebook.com/groups/279218118861800 |
| 7 | Israel Freelance Developers | https://www.facebook.com/groups/367262456327 |
| 8 | Freelancers Networking - Israel | https://www.facebook.com/groups/freelancersnetworkingIL |
| 9 | מתכנתים פוגשים סטארטאפים | https://www.facebook.com/groups/developersmeetstartups |
| 10 | AI Agents Israel - קלוד קוד וסוכני בינה מלאכותית | https://www.facebook.com/groups/1266824747259615 |
| 11 | הכול על אוטומציות בינה מלאכותית AI - IL | https://www.facebook.com/groups/automationisrael |
| 12 | N8n ישראל הקבוצה הרשמית | https://www.facebook.com/groups/n8nil |
| 13 | אופק עסקי - אוטומציה ובינה מלאכותית | https://www.facebook.com/groups/482067651607538 |
| 14 | Computer Vision Israel (private) | https://www.facebook.com/groups/1831991027038183 |
| 15 | עיבוד תמונה, ראיה ממוחשבת, למידת מכונה ולמידה עמוקה | https://www.facebook.com/groups/320942198348539 |
| 16 | Machine & Deep Learning Israel | https://www.facebook.com/groups/MDLI1 |
| 17 | דרוש מתכנת לעבודה לפי פרוייקטים | https://www.facebook.com/groups/262663949723327 |
| 18 | דרושים פרילנסרים קבלני משנה בכל התחומים | https://www.facebook.com/groups/557735016862777 |
| 19 | פרילנסרים ומשרות פרילנס Jobonline | https://www.facebook.com/groups/776851981391261 |
| 20 | דרושים להייטק & פרילנסרים | https://www.facebook.com/groups/jobsFor.High.tech |
| 21 | (Or found a voice-AI-agent client ask here, 2026-11-21) | https://www.facebook.com/groups/1027511938680919 |

### Tier B — founders and business owners (work shows up as "who can build…")

| # | Group | Link |
|---|---|---|
| 21 | קהילת יזמים/סטארטאפים (Apps) (private) | https://www.facebook.com/groups/appsentrepreneur |
| 22 | בינה מלאכותית ישראל - AI Israel - עסקים, יזמות | https://www.facebook.com/groups/ai.israel.official |
| 23 | ארגון ה-AI הישראלי - בינה מלאכותית לארגונים | https://www.facebook.com/groups/israelaiorg |
| 24 | Israeli entrepreneurs - יזמים ישראלים | https://www.facebook.com/groups/yazamutIsrael |
| 25 | קהילת היזמים של ישראל - Start A Startup | https://www.facebook.com/groups/506523693145809 |
| 26 | המשבשים: יזמים, משקיעים וסטארטאפים | https://www.facebook.com/groups/223303087850326 |
| 27 | אאוטסורסינג - מיקור חוץ | https://www.facebook.com/groups/7588730134550590 |
| 28 | דרושים מתכנתים ובוני אתרים | https://www.facebook.com/groups/drushimboneiatarim |
| 29 | משרות הייטק חלקיות בין חברים | https://www.facebook.com/groups/high.tech.part.time.jobs.israel |
| 30 | משרות פרילאנסר/שכיר ב-Remote | https://www.facebook.com/groups/197859277728196 |

Pure full-time "דרושים הייטק" boards are left out on purpose: their posts gate out as
full-time and would only fill the inbox.

## What happens next

Each mail becomes one lead per post, labelled `facebook/<group name>`, and goes through
the normal gate → score → Telegram push. The parser was built against synthetic mails
(no real one existed), so the first real notification is the test: if a group post you
saw does not reach Telegram within ~10 minutes, that mail's format needs a parser fix.
