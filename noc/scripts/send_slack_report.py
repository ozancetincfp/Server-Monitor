"""Slack disk report. Cron starts it every hour, but it only sends during the report hours
(SLACK_REPORT_HOURS in SLACK_REPORT_TIMEZONE: by default 8:00, 12:00 and 16:00 in Los Angeles).

Run from the noc folder:
    python -m scripts.send_slack_report          sends only during a report hour (what cron runs)
    python -m scripts.send_slack_report --now    sends right away, whatever the time
"""

import argparse
import logging

from core.config import settings
from core.database import SessionLocal
from services import notifier_service

logger = logging.getLogger("noc.slack_report")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Send the NOC disk report to Slack.")
    parser.add_argument("--now", action="store_true", help="send right away, whatever the time")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if not args.now and not notifier_service.is_report_time():
        logger.info(f"Not a report hour in {settings.slack_report_timezone}, nothing sent.")
        return
    with SessionLocal() as db:
        notifier_service.send_disk_report(db)


if __name__ == "__main__":
    main()
