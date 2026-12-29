import logging
from datetime import UTC, datetime

from core.database import SessionLocal
from notifier_slack import send_to_slack
from services.server_service import count_statuses, get_servers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("noc.slack_report")

STATUS_EMOJI = {
    "CRITICAL": ":red_circle:",
    "WARNING": ":large_yellow_circle:",
    "OK": ":large_green_circle:",
    "OFFLINE": ":black_circle:",
}

STATUS_COLOR = {
    "CRITICAL": "danger",
    "WARNING": "warning",
    "OK": "good",
    "OFFLINE": "#808080",
}


def build_report(servers, counts, checked_at):
    timestamp = int(checked_at.timestamp())
    fallback = checked_at.strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"*NOC disk report* — <!date^{timestamp}^{{date_short_pretty}} {{time}}|{fallback}>"]

    summary = []
    for status, number in counts.items():
        summary.append(f"{STATUS_EMOJI[status]} {number} {status}")
    lines.append(f"{len(servers)} servers:   " + "   ".join(summary))

    attachments = []
    for server in servers:
        server_lines = [
            f"*{server['hostname']}* — {server['status']} (last seen {server['last_seen_ago']})"
        ]
        if server["status"] == "OFFLINE":
            for disk in server["disks"]:
                if disk["status"] != "OK":
                    server_lines.append(
                        f"_last known:_ `{disk['mount']}`  {disk['use_percent']}%  {disk['status']}"
                    )
        else:
            for disk in server["disks"]:
                server_lines.append(
                    f"{STATUS_EMOJI[disk['status']]} `{disk['mount']}`  {disk['use_percent']}%  {disk['status']}"
                )
        attachments.append(
            {
                "color": STATUS_COLOR[server["status"]],
                "text": "\n".join(server_lines),
                "mrkdwn_in": ["text"],
            }
        )

    return "\n".join(lines), attachments


def send_report():
    with SessionLocal() as db:
        summaries = get_servers(db)
    counts = count_statuses(summaries)
    servers = [summary.model_dump() for summary in summaries]
    checked_at = datetime.now(UTC)
    text, attachments = build_report(servers, counts, checked_at)
    send_to_slack(text, attachments)


if __name__ == "__main__":
    send_report()