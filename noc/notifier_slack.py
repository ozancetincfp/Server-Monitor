import logging
import os

import requests

logger = logging.getLogger("noc.slack")

def send_to_slack(text, attachments=None):
    url = os.environ.get("SLACK_WEBHOOK_URL", "")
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