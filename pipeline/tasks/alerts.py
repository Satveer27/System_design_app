"""Discord alerts for failed Airflow tasks."""

import json
import logging
import os
from collections.abc import Mapping
from http.client import HTTPException
from typing import Any
from urllib.request import Request, urlopen

DISCORD_MESSAGE_LIMIT = 2000

log = logging.getLogger(__name__)


def format_failure(dag_id: str, task_id: str, error: BaseException | str | None) -> str:
    if isinstance(error, BaseException):
        error = f"{type(error).__name__}: {error}"
    lines = [
        "Airflow task failed",
        f"DAG: {dag_id}",
        f"Task: {task_id}",
        f"Error: {error or 'unknown'}",
    ]
    message = "\n".join(lines)
    return message[:DISCORD_MESSAGE_LIMIT]


def send_alert(message: str) -> None:
    """Posts to DISCORD_WEBHOOK_URL. Logs the message if it cannot be sent."""
    url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not url:
        log.error("DISCORD_WEBHOOK_URL is not set, alert not sent:\n%s", message)
        return
    body = {"content": message, "allowed_mentions": {"parse": []}}
    try:
        request = Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "fpl-pipeline"},
        )
        # nosemgrep
        with urlopen(request, timeout=15):  # nosec B310
            pass
    except (OSError, HTTPException, ValueError) as error:
        reason = type(error).__name__
        log.error("Discord alert failed (%s), alert not sent:\n%s", reason, message)


def alert_task_failure(context: Mapping[str, Any]) -> None:
    """Airflow on_failure_callback."""
    task_instance = context["ti"]
    error = context.get("exception")
    send_alert(format_failure(task_instance.dag_id, task_instance.task_id, error))
