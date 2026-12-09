"""Regression suite for the keyword gate, built from leads Or actually rejected.

Every case here is real. Each one reached his table, he caught it by hand, and a
rule was written afterwards. Until now those checks lived as throwaway strings
inside terminal commands - they protected nothing once the window closed.

Both directions are tested on purpose. A gate that rejects everything would
score 100% on the rejections alone, so the cases Or LIKED are the ones that stop
a fix from quietly destroying recall.

Run:  python -X utf8 test_gate.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone

import config
import prefilter
from models import Lead

NOW = datetime.now(timezone.utc)
EVAL_FILE = config.BASE_DIR / "eval_cases.json"

# (name, source, text, posted_at, expected verdict)
CASES = [
    # --- full-time roles that scored 7-8 because LinkedIn alert emails carry
    # only "<title> <company> - <location>", with no employment type ---
    ("KLA full-time", "linkedin/alert",
     "Computer Vision Algorithm Developer KLA Migdal HaEmeq\n5 days ago | 32 applicants\n"
     "Employment type: Full-time\n\nDeveloping computer vision algorithms for wafer inspection.",
     NOW, "gate_full_time"),
    ("Cybord full-time", "linkedin/alert",
     "Mid-Senior Data Scientist Image Analysis Cybord Israel\n2 weeks ago | 41 applicants\n"
     "Employment type: Full-time\n\nImage analysis, computer vision and text reading.",
     NOW, "gate_full_time"),
    # 2026-11-13: the field beats "proof of concept" in the description
    ("Wix easyapply full-time", "linkedin/easyapply",
     "Senior AI Engineer - Marketing AI Transformation at Wix\nLocation: Tel Aviv\n"
     "Employment type: Full-time\n\nDesign and build agentic AI systems. "
     "Not a demo and not a proof of concept. Hands-on building.",
     NOW, "gate_full_time"),
    ("jobicy full-time field", "jobicy",
     "Machine Learning Engineer\nType: Full-Time | Location: Anywhere\n\n"
     "Build a computer vision POC for a freelance marketplace.",
     NOW, "gate_full_time"),
    # 2026-11-13: Reddit discussion subs need someone sought/paid, not "project"
    ("AI_Agents research showcase", "r/AI_Agents",
     "Architectural Gravity - Cross-Model Agent Control Language\n\nThe project centers on "
     "ArcGrav, a prompt-native Agent Control Language for LLM agents. Research ongoing.",
     NOW, "gate_offtopic"),
    ("AI_Agents essay on contracts", "r/AI_Agents",
     "Your AI agent found the right contract. Would you trust it to approve the payment?\n\n"
     "I've been working on ChronoRAG-G, a RAG agent that checks the contract version.",
     NOW, "gate_offtopic"),
    ("AI_Agents owner looking for help", "r/AI_Agents",
     "Building a Custom AI Business Automation System\n\nI'm looking for some help building "
     "AI agents for my factory, budget is flexible.",
     NOW, "pass"),
    ("forhire seeker grad", "r/freelances_forhire",
     "I'm a 24F recent engineering grad with AI/ML research experience in computer vision. "
     "I'm looking for remote work, full-time or part-time.",
     NOW, "gate_seeker"),
    ("forhire open for freelancing", "r/freelances_forhire",
     "Open for freelancing\n\nsubmitted by /u/someone [link] [comments] computer vision",
     NOW, "gate_seeker"),
    ("linkedin contract field", "linkedin",
     "Computer Vision Engineer at Acme\nEmployment type: Contract\n\n"
     "3-month computer vision project, remote.",
     NOW, "pass"),

    # --- expired / stale: an aijobs listing 28 days dead, and a Facebook post
    # from 2024 that looked fresh because FB gives the fetcher no date ---
    ("aijobs expired", "aijobs",
     "Freelance chatbot developer WhatsApp Telegram Discord, Israel remote. "
     "Contract work with LLM APIs and asynchronous programming.",
     NOW - timedelta(days=75), "gate_stale"),
    ("facebook 2024 post", "facebook/Israel Freelance Developers",
     "Card Williams\nMarch 31, 2024\n.\nHello Guys\nI need a freelancer for my project "
     "retyping document images into PDF file. OCR work available.",
     None, "gate_stale"),
    ("abbreviated old date", "facebook/search",
     "Lior Tal Mar 7, 2022 Do you want a chance to work at Google? apply here for the program",
     NOW, "gate_stale"),
    ("closed posting", "linkedin/alert",
     "[CLOSED - no longer accepting applications]\nSenior CV Engineer\n"
     "Employment type: Contract\n\nComputer vision work.", NOW, "gate_closed"),

    # --- seekers: people advertising themselves, in both languages ---
    # --- WhatsApp group chat (2026-10-09): chat is noisy, so a post needs a domain
    # term AND hiring intent; a freelancer advertising himself must not pass ---
    ("wa hebrew client", "whatsapp/Test Group",
     "דרוש פרילנסר לפרויקט ראייה ממוחשבת - זיהוי פגמים בקו ייצור, תקציב 8000 ש\"ח, מי פנוי?",
     NOW, "pass"),
    ("wa english client", "whatsapp/Test Group",
     "Looking for a freelancer for an OCR project extracting data from scanned invoices. "
     "Budget $1500, DM me.", NOW, "pass"),
    ("wa course chat", "whatsapp/Test Group",
     "Good morning everyone, can anyone recommend a good machine learning course for beginners?",
     NOW, "gate_offtopic"),
    ("wa hebrew seeker", "whatsapp/Test Group",
     "מפתח פרילנסר זמין לפרויקטים בתחום בינה מלאכותית ואוטומציה, פנו אליי בפרטי",
     NOW, "gate_seeker"),
    # --- WhatsApp domain QUESTIONS (2026-10-18): a second kind of lead - Or
    # answers, the asker becomes a client. Learner asks stay offtopic. ---
    ("wa hebrew domain question", "whatsapp/Test Group",
     "מישהו מכיר דרך טובה לעשות OCR על חשבוניות סרוקות בעברית? הטסרקט נותן לנו זבל",
     NOW, "question"),
    ("wa english domain question", "whatsapp/Test Group",
     "Has anyone used YOLO for defect detection on a production line? Our false "
     "positives are killing us", NOW, "question"),
    ("wa offtopic question", "whatsapp/Test Group",
     "Does anyone know a good accountant in Tel Aviv for a small company?",
     NOW, "gate_offtopic"),
    ("wa learner question", "whatsapp/Test Group",
     "איך מתחילים ללמוד למידת מכונה? יש המלצה על קורס טוב?", NOW, "gate_noise"),
    # 2026-10-20: a job-board bot's post. Its '?utm_source=' made it a "question".
    ("wa job-board bot link", "whatsapp/Test Group",
     "Machine learning engineer | computer vision\nAcme\nRamat Gan\n19/10/26\n"
     "Python, Image Processing, Deep Learning\nJunior\n"
     "https://jobs.example.io/jobz/edc067eb26?utm_source=wa_x", NOW, "gate_offtopic"),
    # 2026-10-20: the real card format (ㅤ separators + seniority) is a salaried
    # role: full-time, so an in-domain one becomes an outbound prospect.
    ("wa job card", "whatsapp/Test Group",
     "Machine learning engineer | computer vision Acme Ramat Gan 19/10/26 ㅤ Python, "
     "Image Processing, Deep Learning ㅤ Junior ㅤ https://jobs.example.io/jobz/edc067eb26 "
     "-- Set up a saved search?", NOW, "gate_full_time"),
    ("wa hebrew recommendation ask", "whatsapp/Test Group",
     "מישהו מכיר מפתח שמבין בעיבוד תמונה? יש לנו מצלמה בקו ייצור וצריך לזהות פגמים",
     NOW, "pass"),
    ("wa english recommendation ask", "whatsapp/Test Group",
     "Can anyone recommend a freelance computer vision developer? We need to count "
     "people in store camera footage.", NOW, "pass"),
    ("arbeitnow generic AI role", "arbeitnow",
     "Freelance Data Analyst (m/w/d) - remote. Work with AI tools and dashboards "
     "for our marketing team, contract 6 months.", NOW, "gate_offtopic"),
    ("arbeitnow CV contract", "arbeitnow",
     "Freelance Computer Vision Engineer (m/w/d) - remote contract, 6 months. "
     "Object detection with YOLO and OpenCV.", NOW, "pass"),
    ("wa full-time post", "whatsapp/Test Group",
     "דרוש/ה מפתח/ת Computer Vision למשרה מלאה בחברת סטארטאפ בהרצליה, היברידי",
     NOW, "gate_full_time"),
    ("python dev available", "r/PythonJobs",
     "Python Developer Available - Bots, Automation & Custom Scripts. Hi everyone, I'm a "
     "Python developer currently looking to take on freelance work. I can help with: "
     "Telegram bots, workflow automation, API integrations.", NOW, "gate_seeker"),
    ("hebrew self-intro", "facebook/search",
     "היי לכולם, שמי טל כהן, מהנדס תוכנה ויועץ פיתוח, בעל ניסיון בפיתוח וניהול צוותים "
     "מקצה לקצה, מחפש פרויקטים חדשים.", NOW, "gate_seeker"),

    # --- money floors, including currency conversion ---
    ("$30 project", "r/forhire",
     "Need a Python developer for a small OCR script. Budget: $30 for the whole project, "
     "should take an hour or two.", NOW, "gate_lowbudget"),
    ("rupees per hour", "r/forhire",
     "Looking for a computer vision developer, paying ₹500/hr for object detection work.",
     NOW, "gate_lowbudget"),

    # === MUST PASS - the recall half. Or picked the YOLO one as the best lead
    # of an entire batch, and it had survived only by accidentally containing
    # the word "AI" until the domain vocabulary was widened. ===
    ("YOLO defect POC (Or's pick)", "r/computervision",
     "Defects detection using YOLO but hit a wall. I'm working on a proof of concept for "
     "detecting concrete spalling defects. Looking for someone to help with the model, "
     "budget available for the right freelancer.", NOW - timedelta(days=3), "pass"),
    ("opencv gig, no 'AI' word", "r/computervision",
     "Need help with an OpenCV pipeline for bounding box detection, paid freelance project, "
     "remote, budget $3000.", NOW, "pass"),
    # 2026-11-04: announcements with a '?' were routed (and pushed) as questions
    ("wa webinar promo is not a question", "whatsapp/Test Group",
     "מחר ב-20:00 נקיים לייב זום חינמי על AI לעסקים, פה נרשמים. מה יהיה שם? "
     "נעבוד עם סוכני AI בתוך אקסל ונאתר חריגים עם AI", NOW, "gate_noise"),
    # --- 2026-11-05: salaried roles that never say "full-time" (Or: "still I get
    # full time jobs") - a company job-ad template, and a hiremetech WA card ---
    ("salaried ad without the word", "r/search",
     "[Hiring] [Remote] [EMEA] - Product Engineer (Computer Vision + Agentic AI) for "
     "construction safety\n\nTL;DR: Build an AI agent that watches live construction sites. "
     "Remote, ~130-person company. Who we are: a remote-first construction tech company. "
     "What you'll build: an AI system that observes sites through live video. "
     "You might be a fit if you have shipped production vision systems. "
     "Interested? Hiring now, apply via DM.", NOW, "gate_full_time"),
    ("wa hiremetech senior card", "whatsapp/Test Group",
     "Distinguished AI Researcher, Advanced Development Engineer\nLevel: Senior\n"
     "משרה שכנראה תיסגר מהר\nפרטים מלאים והגשה בקישור:\n"
     "https://hiremetech.com/job/152638714?utm_source=wa", NOW, "gate_full_time"),
    ("weekend gig in hours/week stays", "r/search",
     "[Hiring] [Remote] Computer vision annotation QA lead\n\nWe're hiring someone to review "
     "object detection labels. What you'll do: audit YOLO datasets. Requirements: 3 years "
     "of computer vision experience. Commitment: approximately 8-12 hours/week, paid weekly.",
     NOW, "pass"),
    # --- 2026-11-08: AI-training pools reposted across subs (48 of 112 top leads) ---
    ("micro1 repost", "r/MachineLearningJobs",
     "Hiring - ML Engineers (MSc/PhD) | Remote Worldwide | $60-$120/hour\n\nmicro1 is hiring "
     "experienced Machine Learning Engineers for a coding-intensive AI training project. "
     "Type: Contractor, approximately 15 hours/week.", NOW, "gate_ai_training"),
    ("ai code evaluation repost", "r/DataScienceJobs",
     "[Hiring] [Remote] Python, ML & Data Engineers for Async AI Code Evaluation | Up to "
     "$150+ USD / hr\n\nSeeking Python developers for flexible, 100% asynchronous remote "
     "contract work evaluating, debugging, and benchmarking AI-generated code.",
     NOW, "gate_ai_training"),
    ("mercor's own listing stays", "mercor",
     "Machine Learning Expert at Deeptune | Type: contract (hourly) | Rate: 150.0-200.0 "
     "USD/hourly | Hours/wk: 20 | Location: Remote\n\nTrain and evaluate frontier AI models "
     "in PyTorch.", NOW, "pass"),
    ("client wants an AI training pipeline", "r/computervision",
     "[Hiring] Need a contractor to build our AI training pipeline for a YOLO defect "
     "detector, paid project, budget $4000, remote.", NOW, "pass"),
    ("outlier detection is not Outlier AI", "r/forhire",
     "[Hiring] Freelance ML engineer for outlier detection on sensor data, $90/hr, "
     "about 2 weeks, remote.", NOW, "pass"),
    # --- 2026-11-11: WhatsApp noise pushed in 3 weeks (0 of 18 pushes were real) ---
    ("hebrew recruiter ad", "whatsapp/Test Group",
     "לחברה מובילה באזור חיפה דרוש.ה מוביל/ת AI וחדשנות דיגיטלית. במסגרת התפקיד: הובלת "
     "טרנספורמציה דיגיטלית בשילוב AI. נדרש ניסיון מעשי בארגונים. לפרטים אצלי", NOW,
     "gate_full_time"),
    ("gendered freelance ask stays", "whatsapp/Test Group",
     "דרוש/ה מפתח/ת פרילנסר לפרויקט OCR על חשבוניות, תקציב 6000 ש\"ח, עבודה מרחוק",
     NOW, "pass"),
    ("freelancer looking for clients", "whatsapp/Test Group",
     "היי לכולם, קוראים לי עומר ואני ארכיטקט ענן. אני כרגע מחפש לקוחות עם עסק קיים "
     "שמחפש להתייעל עם אוטומציה וסוכני AI", NOW, "gate_seeker"),
    ("studio showing its project", "whatsapp/Test Group",
     "רוצה לשתף אתכם בפרויקט מיוחד במינו שסיימנו לאחרונה עבור מותג אופנה - אתר עם "
     "התאמה אישית מבוססת AI", NOW, "gate_seeker"),
    ("xplace link reshared in a group", "whatsapp/Test Group",
     "דרוש פרילנסר לפרויקט ראייה ממוחשבת, תקציב 5000 ש\"ח. פרטים: "
     "https://www.xplace.com/il/job/123456", NOW, "gate_paywall"),
    ("wa real OCR question", "whatsapp/Test Group",
     "מישהו מכיר ספרייה טובה ל-OCR על חשבוניות בעברית? יש לנו אלפי סריקות בחודש",
     NOW, "question"),
    ("hebrew client post", "facebook/דרושים מתכנתים ואנשי פיתוח",
     "דרוש מפתח פרילנסר לפרויקט ראייה ממוחשבת - זיהוי אובייקטים בוידאו. עבודה מרחוק, "
     "תקציב 15000 שח, כחודשיים.", NOW, "pass"),
    # 2026-11-16: how Israeli clients actually ask in Facebook/WhatsApp groups.
    # Each of these died as offtopic/seeker/community before the Hebrew widening.
    ("he: who can build me an app", "facebook/זירת פרילנסרים",
     "מי יכול לבנות לי אפליקציה לניהול תורים? אשלם טוב", NOW, "pass"),
    ("he: telegram bots", "facebook/זירת פרילנסרים",
     "מי בונה בוטים לטלגרם? צריך משהו פשוט לעסק שלי", NOW, "pass"),
    ("he: n8n with glued prefix", "whatsapp/Test Group",
     "מחפש מישהו שיבנה לי אוטומציה בn8n לחיבור בין המערכות בעסק, בתשלום כמובן", NOW, "pass"),
    ("he: client call to action is not a seeker", "facebook/פרילנסרים בהייטק",
     "מחפש מפתח לפרויקט זיהוי תמונה קצר, תקציב 6000 שח. פנו אליי בפרטי", NOW, "pass"),
    ("he: client requirement is not a seeker", "facebook/דרושים מפתחים ומתכנתים",
     "דרוש מתכנת בעל ניסיון בפיתוח מערכות ראייה ממוחשבת לפרויקט של חודשיים, תקציב 20000 שח",
     NOW, "pass"),
    ("he: founder developing a product", "facebook/פרילנסרים בהייטק",
     "אני מפתח מוצר בתחום הבינה המלאכותית ומחפש מישהו לפרויקט עיבוד תמונה בתשלום", NOW, "pass"),
    ("he: paying client ends with a thank-you", "facebook/זירת פרילנסרים",
     "דרוש פרילנסר לבניית דשבורד נתונים לעסק, תקציב 5000 שח. נשמח לעזרה!", NOW, "pass"),
    ("he: freelancer ad still a seeker", "whatsapp/Test Group",
     "מפתח פרילנסר זמין לפרויקטים בתחום הבינה המלאכותית והאוטומציה. פנו אליי בפרטי",
     NOW, "gate_seeker"),
    ("he: self-intro still a seeker", "facebook/פרילנסרים בהייטק",
     "אני מתכנת בעל ניסיון בפיתוח מערכות בינה מלאכותית, מקבל לקוחות חדשים לפרויקטים",
     NOW, "gate_seeker"),
    ("he: tech partner without budget", "facebook/פרילנסרים בהייטק",
     "מחפשים שותף טכנולוגי למיזם בינה מלאכותית, אין תקציב כרגע אבל יש חזון", NOW, "partnership"),
    ("hourly at target rate", "r/MachineLearningJobs",
     "Hiring a Robotics ML expert for MuJoCo simulation and RL, remote contract, "
     "$100-150/hr, part-time.", NOW, "pass"),
    ("$50/hour is fine", "r/forhire",
     "Looking for a computer vision engineer for an OCR pipeline. Rate is $50/hour, "
     "remote, ongoing contract work.", NOW, "pass"),
    # 2026-11-24: two Claude-group asks Or wanted within a minute (paraphrased - the
    # repo is public). "not a course" killed the second one as a course ad.
    ("he: private Claude lessons (typo)", "facebook/קלוד",
     "מחפשת מןרה פרטי לכמה שיעןרי קלוד לדברים ספציפיים לעסק שלי. כדי לחסוך זמן", NOW, "pass"),
    ("he: Claude setup, not a course", "facebook/קלוד",
     "היי לכולם, אני מחפש איש מקצוע שמתמחה בClaude שיעזור לי בבנייה והטמעה בעסק, "
     "לא קורס אינטרנטי ולא סילבוס מאפס. אוטומציות וזרימות עבודה, ליווי 1 על 1, "
     "שקיפות לגבי מחיר. מוזמנים להגיב ואכתוב בפרטי", NOW, "pass"),
    ("he: bell snippet, Claude expert", "facebook/קלוד",
     "היי לכולם, אני מחפש איש מקצוע שמתמחה בClaude ויוכל...", NOW, "pass"),
    ("he: a real course ad is still noise", "facebook/קלוד",
     "קורס Claude למתחילים לבעלי עסקים - 6 מפגשים בזום, הרשמה בקישור", NOW, "gate_noise"),
    # 2026-12-01 audit of 30 days of pushes (paraphrased - the repo is public)
    ("seeker: 'Available for small ...' title", "r/PythonJobs",
     "Available for small Python, Excel & PDF automation\n\nI am taking up a few short-term "
     "freelance assignments and can help with PDF tables to Excel, data cleaning and API "
     "integrations. I can review the scope and provide a fixed quote.", NOW, "gate_seeker"),
    ("seeker: [ForHire] without a space", "r/PythonJobs",
     "[ForHire] [FullRemote] Python automation and OCR data extraction | $30/hr", NOW, "gate_seeker"),
    ("seeker: 20F looking for freelancing", "r/freelances_forhire",
     "20F looking for freelancing in machine learning and data", NOW, "gate_seeker"),
    ("seeker: looking for a freelance AI project", "r/MachineLearningJobs",
     "Looking for a freelance AI project, currently an AI lead with hands-on LLM and "
     "computer vision experience.", NOW, "gate_seeker"),
    ("he seeker: next professional challenge", "facebook/דרושים",
     "היי לכולם, אני מחפש את האתגר המקצועי הבא שלי בתחום ה-AI", NOW, "gate_seeker"),
    ("client: 'I'm available for a call' is not a seeker", "r/forhire",
     "[Hiring] Need a computer vision engineer to build a defect detection POC. Budget "
     "$3k. I'm available for a call this week.", NOW, "pass"),
    ("he promo: lab notebook beta", "whatsapp/AgTech",
     "שלום לכולם, אני חוקרת במעבדה. מצאתי את עצמי מחפשת פרוטוקולים ישנים, אז בנינו מחברת "
     "מעבדה דיגיטלית משולבת AI. גרסת הבטא עלתה לאוויר! למצטרפים הראשונים 3 חודשים חינם, "
     "לא מתאים לתקציב של סטודנטים זה נגמר", NOW, "gate_promo"),
    ("he promo: built an AI app, open beta", "whatsapp/SaaS",
     "היי לכולם, בניתי אפליקציית AI והיא עכשיו בבטא פתוחה, אשמח לפידבק", NOW, "gate_promo"),
    ("he: built an MVP and seeks a developer stays", "whatsapp/SaaS",
     "בנינו MVP לסוכן AI ואנחנו מחפשים מפתח פרילנסר להמשך, בתשלום", NOW, "pass"),
    ("he employer: 'looking for work?' + send CV", "whatsapp/משרות",
     "מחפשים עבודה? אנחנו חברה שבונה מערכות עם Make ו-Claude וסוכני AI. אתם מנהלים "
     "פרויקטים מאפיון ועד הטמעה. דברו איתי ותעבירו לי קורות חיים", NOW, "gate_full_time"),
    ("he: client hourly Claude Code expert (2026-12-01 miss)", "facebook/cladue",
     "מחפש מומחה בקלוד קוד על בסיס שעתי, מיומן בהקמת פרויקטים וסקילים. משימות עבור כמה "
     "לקוחות שלי, לפי בנק שעות, 100 ש\"ח לשעה מול חשבונית", NOW, "pass"),
    ("r: 'Looking for AI/ML engineer' without article", "r/mljobs",
     "Looking for AI/ML engineer\n\nsubmitted by /u/someone", NOW, "pass"),
    ("r: bare 'freelance' showcase in a jobs sub", "r/PythonJobs",
     "Built a freelance invoice parser with OCR over the weekend, here is how it works", NOW,
     "gate_offtopic"),
]

# Client-ask floor (scorer.enforce_client_ask): (name, source, text, model score,
# red flags, summary, expected score). The model's verdict is stubbed - this checks
# the deterministic guard, which is what decides a push for these short asks.
FLOOR_CASES = [
    ("he: seeks a sales partner, not a builder", "facebook/search",
     "מחפש איש מכירות לשותפות אנחנו שני שותפים שבנו את Aria מנהלת לקוחות AI לעסקים", 1,
     [], "Seeks a sales person.", 1),
    ("he: private Claude lessons", "facebook/קלוד",
     "מחפשת מןרה פרטי לכמה שיעןרי קלוד לדברים ספציפים לע...", 4,
     ["vague scope"], "Seeks private lessons for a business.", 6),
    ("he: Claude expert for a business", "facebook/קלוד",
     "היי לכולם, אני מחפש איש מקצוע שמתמחה בClaude ויוכל...", 3,
     ["vague scope", "no budget"], "Wants hands-on help, not an online course.", 6),
    ("invented equity flag ignored", "facebook/קלוד",
     "מחפשת מןרה פרטי לכמה שיעןרי קלוד לדברים ספציפים לע...", 4,
     ["equity only", "may be filled"], "Seeks a private tutor for Claude.", 6),
    ("real equity ask stays low", "facebook/קלוד",
     "מחפש מישהו שמתמחה בקלוד לבנות סוכן, תמורת אחוזים במיזם", 4,
     ["equity only"], "Equity for building an agent.", 4),
    ("offer stays low", "facebook/קלוד",
     "מחפשים מישהו ללמוד קלוד? אני נותן שיעורים פרטיים", 2,
     ["offer"], "The author offers lessons.", 2),
    ("off-domain ask stays low", "facebook/קלוד",
     "מחפש מישהו שיעזור לי להעביר דירה בשבוע הבא", 2, [], "Moving help.", 2),
]


def run_floor() -> list[tuple]:
    import scorer
    from models import LeadScore
    failed = []
    for name, source, text, model, flags, summary, expected in FLOOR_CASES:
        s = LeadScore(score=model, red_flags=list(flags), summary=summary)
        got = scorer.enforce_client_ask(s, Lead(source=source, url="https://example.com/x",
                                                raw_text=text)).score
        ok = got == expected
        if not ok:
            failed.append((f"floor: {name}", expected, got))
        print(f"{'PASS' if ok else 'FAIL'}  floor {expected:<10} got={got:<16} {name}")
    return failed


# Pre-push author check (scorer.confirm_client) and the bell-snippet cap, with the
# model's answer stubbed: (name, source, text, score in, author answer or None,
# expected score). None = no backend answered, the score must stand.
CONFIRM_CASES = [
    ("seller capped", "r/PythonJobs", "Available for Python automation work", 8,
     {"author": "seller", "engineering": True, "why": "offers services"}, 2),
    ("employer capped", "whatsapp/jobs", "We are hiring a PM, send your CV", 7,
     {"author": "employer", "engineering": True, "why": "job ad"}, 4),
    ("buyer of non-engineering capped", "facebook/x", "מחפשים חשבת שכר פרילנסרית", 7,
     {"author": "buyer", "engineering": False, "why": "payroll"}, 3),
    ("buyer of AI lessons kept", "facebook/x", "מחפשת מורה פרטי לשיעורי קלוד לעסק שלי", 7,
     {"author": "buyer", "engineering": False, "why": "tutor"}, 7),
    ("buyer kept", "facebook/cladue", "מחפש מומחה בקלוד קוד על בסיס שעתי, 100 ש\"ח לשעה", 8,
     {"author": "buyer", "engineering": True, "why": "hourly Claude Code work"}, 8),
    ("no answer keeps the score", "r/forhire", "[Hiring] OCR pipeline, $80/hr", 8, None, 8),
    ("bell snippet without an ask capped", "facebook/x",
     "כדי לבנות מערכת טובה לעסק חייבים לחשוב על...", 8, None, 5),
    ("bell snippet with an ask kept", "facebook/x",
     "מחפש מישהו שיודע לבנות סוכן AI קולי לעסק...", 7, None, 7),
    # 2026-12-08: real leads the check capped in its first week, and the caps
    # next to them that were right
    ("hiring title with freelance is a buyer", "r/forhire",
     "[Hiring] Job spotlight: Freelance AI Developer\n\nWe need help with an agent.", 8,
     {"author": "employer", "engineering": True, "why": "job ad"}, 8),
    ("hiring title with part-time is a buyer", "hn/whoishiring",
     "Hiring a part-time Remote Backend Engineer\n\nPython, some ML.", 6,
     {"author": "employer", "engineering": True, "why": "job ad"}, 6),
    ("hiring title, salaried, stays capped", "r/MachineLearningJobs",
     "[Hiring] Senior AI Engineer\n\nJoin our team, send your CV.", 7,
     {"author": "employer", "engineering": True, "why": "job ad"}, 4),
    ("freelance only in the body stays capped", "r/hiring",
     "We are hiring a Head of AI\n\nOur freelance network is growing.", 7,
     {"author": "employer", "engineering": True, "why": "job ad"}, 4),
    ("he: lacks a supplier is a buyer", "facebook/x",
     "בניתי לידידה מערכת לניהול לקוחות, חסר לי ספק שאפשר לסמוך עליו להמשך הפיתוח", 7,
     {"author": "seller", "engineering": True, "why": "showcase"}, 7),
    ("showcase without an ask stays capped", "facebook/x",
     "בניתי לידידה מערכת לניהול לקוחות, מוזמנים לנסות ולתת פידבק", 7,
     {"author": "seller", "engineering": True, "why": "showcase"}, 2),
    ("bell snippet with an ask survives a seller answer", "facebook/x",
     "מחפש מפתח שיבנה לי בוט לוואטסאפ לעסק שלי, מי ש...", 7,
     {"author": "seller", "engineering": True, "why": "ad"}, 7),
    ("service ad stays capped", "facebook/x",
     "בונים סוכני AI לעסקים, הקמה תוך שבוע, דברו איתנו", 6,
     {"author": "seller", "engineering": True, "why": "ad"}, 2),
]

# Tool-recommendation posts are advice, not leads (scorer.enforce_advice on the
# post text): (name, source, text, score in, expected)
ADVICE_CASES = [
    ("he: knows an invoicing program", "facebook/x",
     "מישהו מכיר תוכנה להפקת חשבוניות אוטומטית שעובדת עם AI?", 7, 4),
    ("free or low-cost avatar tool", "r/AI_Agents",
     "Is there a free or low-cost AI avatar I can use for my videos?", 7, 4),
    ("recommend a developer is not a tool ask", "facebook/x",
     "מישהו מכיר מפתח שיכול לבנות לי תוכנה להפקת חשבוניות? בתשלום", 7, 7),
]


def run_advice() -> list[tuple]:
    import scorer
    from models import LeadScore
    failed = []
    for name, source, text, model, expected in ADVICE_CASES:
        lead = Lead(source=source, url="https://example.com/x", raw_text=text)
        got = scorer.enforce_advice(LeadScore(score=model, summary="x"), lead).score
        ok = got == expected
        if not ok:
            failed.append((f"advice: {name}", expected, got))
        print(f"{'PASS' if ok else 'FAIL'}  advice  {expected:<8} got={got:<16} {name}")
    return failed


def run_confirm() -> list[tuple]:
    import config
    import scorer
    from models import LeadScore
    failed = []
    real_ask, real_flag = scorer.ask_author, config.CONFIRM_CLIENT
    config.CONFIRM_CLIENT = True
    try:
        for name, source, text, model, answer, expected in CONFIRM_CASES:
            scorer.ask_author = lambda lead, a=answer: a
            lead = Lead(source=source, url="https://example.com/x", raw_text=text)
            s = LeadScore(score=model, summary="x")
            got = scorer.confirm_client(scorer.enforce_snippet(s, lead), lead).score
            ok = got == expected
            if not ok:
                failed.append((f"confirm: {name}", expected, got))
            print(f"{'PASS' if ok else 'FAIL'}  confirm {expected:<8} got={got:<16} {name}")
    finally:
        scorer.ask_author, config.CONFIRM_CLIENT = real_ask, real_flag
    return failed


def _load_user_cases() -> list[tuple]:
    """Cases Or added by replying to a Telegram push (feedback.py)."""
    if not EVAL_FILE.exists():
        return []
    try:
        raw = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    out = []
    for c in raw:
        posted = None
        if c.get("posted_at"):
            try:
                posted = datetime.fromisoformat(c["posted_at"])
            except ValueError:
                pass
        out.append((f"user:{c['verdict']} {c['url'][:40]}", c["source"],
                    c["text"], posted, c["expect"]))
    return out


def run() -> int:
    cases = CASES + _load_user_cases()
    failed = []
    for name, source, text, posted, expected in cases:
        got = prefilter.classify(Lead(source=source, url="https://example.com/x",
                                      raw_text=text, posted_at=posted))
        ok = got == expected
        # Or's "not relevant" tap names no gate: any rejection honours it
        if name.startswith("user:") and expected.startswith("gate_") and got.startswith("gate_"):
            ok = True
        if not ok:
            failed.append((name, expected, got))
        print(f"{'PASS' if ok else 'FAIL'}  {expected:16} got={got:16} {name}")
    failed += run_floor()
    failed += run_confirm()
    failed += run_advice()
    total = len(cases) + len(FLOOR_CASES) + len(CONFIRM_CASES) + len(ADVICE_CASES)
    print()
    print(f"{total - len(failed)}/{total} passed"
          f"  ({len(CASES)} built-in, {len(cases) - len(CASES)} from your replies,"
          f" {len(FLOOR_CASES)} client-ask floor, {len(CONFIRM_CASES)} author check,"
          f" {len(ADVICE_CASES)} tool-advice)")
    if failed:
        print("\nFAILURES:")
        for n, e, g in failed:
            print(f"  {n}: expected {e}, got {g}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run())
