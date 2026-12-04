import json
import logging
from email.message import Message
from http.client import RemoteDisconnected
from types import SimpleNamespace
from unittest.mock import MagicMock
from urllib.error import HTTPError, URLError

import pytest

from tasks import alerts

MESSAGE_HEAD = "Airflow task failed\nDAG: hourly_sync\nTask: load_players\n"

WEBHOOK_URL = "https://discord.example/api/webhooks/1/secret-token"


@pytest.fixture
def urlopen(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock = MagicMock()
    monkeypatch.setattr(alerts, "urlopen", mock)
    return mock


@pytest.fixture
def webhook(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", WEBHOOK_URL)


def sent_payload(urlopen: MagicMock) -> dict[str, object]:
    request = urlopen.call_args.args[0]
    payload: dict[str, object] = json.loads(request.data)
    return payload


def failure_context(**extra: object) -> dict[str, object]:
    return {
        "ti": SimpleNamespace(dag_id="hourly_sync", task_id="load_players"),
        **extra,
    }


def test_message_names_the_dag_task_and_error() -> None:
    message = alerts.format_failure("hourly_sync", "load_players", KeyError("now_cost"))

    assert message == MESSAGE_HEAD + "Error: KeyError: 'now_cost'"


def test_message_accepts_an_error_given_as_text() -> None:
    message = alerts.format_failure("hourly_sync", "load_players", "worker lost")

    assert message.endswith("\nError: worker lost")


def test_message_says_when_the_error_is_unknown() -> None:
    message = alerts.format_failure("hourly_sync", "load_players", None)

    assert message.endswith("\nError: unknown")


def test_long_message_is_cut_to_the_discord_limit() -> None:
    message = alerts.format_failure(
        "hourly_sync", "load_players", ValueError("x" * 5000)
    )

    assert len(message) == 2000
    assert message.startswith(MESSAGE_HEAD)


def test_failed_task_is_posted_to_the_webhook(
    webhook: None, urlopen: MagicMock
) -> None:
    alerts.alert_task_failure(failure_context(exception=RuntimeError("boom")))

    request = urlopen.call_args.args[0]
    assert request.full_url == WEBHOOK_URL
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == "application/json"
    assert request.get_header("User-agent") == "fpl-pipeline"
    assert urlopen.call_args.kwargs == {"timeout": 15}
    assert sent_payload(urlopen) == {
        "content": MESSAGE_HEAD + "Error: RuntimeError: boom",
        "allowed_mentions": {"parse": []},
    }


def test_failure_without_an_exception_is_still_posted(
    webhook: None, urlopen: MagicMock
) -> None:
    alerts.alert_task_failure(failure_context())

    assert str(sent_payload(urlopen)["content"]).endswith("\nError: unknown")


@pytest.mark.parametrize("url", [None, ""])
def test_without_a_webhook_the_failure_is_only_logged(
    url: str | None,
    monkeypatch: pytest.MonkeyPatch,
    urlopen: MagicMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    if url is None:
        monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    else:
        monkeypatch.setenv("DISCORD_WEBHOOK_URL", url)

    alerts.alert_task_failure(failure_context(exception=RuntimeError("boom")))

    urlopen.assert_not_called()
    assert "DISCORD_WEBHOOK_URL is not set" in caplog.text
    assert "hourly_sync" in caplog.text
    assert "load_players" in caplog.text
    assert "boom" in caplog.text


@pytest.mark.parametrize(
    "error",
    [
        HTTPError(WEBHOOK_URL, 429, "Too Many Requests", Message(), None),
        URLError("no route"),
        TimeoutError(),
        RemoteDisconnected("closed"),
        ValueError(f"unknown url type: {WEBHOOK_URL}"),
    ],
)
def test_failed_send_is_logged_without_the_webhook_url(
    error: Exception,
    webhook: None,
    urlopen: MagicMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    urlopen.side_effect = error

    alerts.alert_task_failure(failure_context(exception=RuntimeError("boom")))

    assert [record.levelno for record in caplog.records] == [logging.ERROR]
    assert type(error).__name__ in caplog.text
    assert "boom" in caplog.text
    assert "secret-token" not in caplog.text


def test_malformed_webhook_url_does_not_raise(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "not-a-url")

    alerts.send_alert("hello")

    assert "ValueError" in caplog.text
