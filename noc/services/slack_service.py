import logging

import requests

from core.config import settings

logger = logging.getLogger("noc.slack")


def send_to_slack(text: str, attachments: list[dict] | None = None) -> bool:
    """Post one message to the Slack webhook. Returns True if Slack accepted it."""
    url = settings.slack_webhook_url.get_secret_value()
    if not url:
        logger.info(f"SLACK_WEBHOOK_URL is not set. The message would have been:\n{text}")
        return False
    try:
        payload = {"text": text}
        if attachments:
            payload["attachments"] = attachments
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
    except requests.RequestException as error:
        logger.error(f"Could not send to Slack: {error}")
        return False
    logger.info("Message sent to Slack")
    return True
