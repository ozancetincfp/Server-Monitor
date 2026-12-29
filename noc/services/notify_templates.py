from datetime import datetime

from schemas.server import ServerSummary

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


def login_message(name: str, email: str, login_count: int) -> str:
    return f":key: *{name}* ({email}) signed in to the NOC (login #{login_count})"


def disk_report(
    servers: list[ServerSummary], counts: dict[str, int], checked_at: datetime
) -> tuple[str, list[dict]]:
    """The hourly report: one summary text plus one colored box (attachment) per server."""
    timestamp = int(checked_at.timestamp())
    fallback = checked_at.strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"*NOC disk report* — <!date^{timestamp}^{{date_short_pretty}} {{time}}|{fallback}>"]

    summary = [f"{STATUS_EMOJI[status]} {number} {status}" for status, number in counts.items()]
    lines.append(f"{len(servers)} servers:   " + "   ".join(summary))

    attachments = []
    for server in servers:
        server_lines = [f"*{server.hostname}* — {server.status} (last seen {server.last_seen_ago})"]
        if server.status == "OFFLINE":
            for disk in server.disks:
                if disk.status != "OK":
                    server_lines.append(f"_last known:_ `{disk.mount}`  {disk.use_percent}%  {disk.status}")
        else:
            for disk in server.disks:
                server_lines.append(
                    f"{STATUS_EMOJI[disk.status]} `{disk.mount}`  {disk.use_percent}%  {disk.status}"
                )
        attachments.append(
            {
                "color": STATUS_COLOR[server.status],
                "text": "\n".join(server_lines),
                "mrkdwn_in": ["text"],
            }
        )

    return "\n".join(lines), attachments
