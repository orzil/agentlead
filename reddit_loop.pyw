"""Home Reddit trickle, started from the Startup folder (Task Scheduler is
access-denied on this account, same as wa_loop). One Reddit feed every 40 s plus
the cloud-lead sync, Facebook mail and WhatsApp name rating; logs to
reddit_loop.log. See config.REDDIT_TRICKLE_SECONDS.

Restarts itself if the loop ever dies: a pythonw process has no console, so a
crash on 2026-11-06 went unnoticed for 2 days."""
import logging
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
sys.path.insert(0, str(HERE))
os.environ.setdefault("AGENT_LOG", str(HERE / "reddit_loop.log"))
# feedback (2026-12-01): Telegram replies and verdict buttons are read HERE,
# where the pushes come from; the cloud skips it while this loop's heartbeat lives
sys.argv = ["main.py", "--only", "reddit_trickle,cloud_sync,agency_mail,email_fb,wa_rate,feedback,discourse,held_report,scoring_watch"]

import main  # noqa: E402

while True:
    try:
        main.main()
    except KeyboardInterrupt:
        raise
    except BaseException as e:      # SystemExit included: never stay down
        logging.getLogger("reddit_loop").exception("loop died (%s); restarting in 60s", e)
    time.sleep(60)
