from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.config import S3Settings
from botocore.client import BaseClient
from botocore.exceptions import EndpointConnectionError
from conftest import REGION, SETTING_VALUES
from post_gameweek_helpers import BUCKET
from pydantic import ValidationError

from tasks import raw_store
from tasks.raw_store import RawResponse, RawStore, RawStoreError

FIXTURE = Path(__file__).parents[2] / "backend/tests/fixtures/bootstrap_static.json"

pytestmark = pytest.mark.usefixtures("settings_environment")


def set_time(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr(raw_store, "utc_now", lambda: moment)


def saved_keys(s3: BaseClient) -> list[str]:
    return [item["Key"] for item in s3.list_objects_v2(Bucket=BUCKET)["Contents"]]


def test_key_holds_the_endpoint_and_utc_timestamp(
    store: RawStore, s3: BaseClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_time(monkeypatch, datetime(2026, 11, 30, 9, 5, 7, 42, tzinfo=UTC))

    key = store.save("bootstrap-static", b"{}")

    assert key == "bootstrap-static/20261130T090507000042Z.json"
    assert saved_keys(s3) == [key]


def test_key_holds_the_gameweek(
    store: RawStore, s3: BaseClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_time(monkeypatch, datetime(2026, 11, 30, tzinfo=UTC))

    key = store.save("event-live", b"{}", gameweek=7)

    assert key == "event-live/gw7/20261130T000000000000Z.json"
    assert saved_keys(s3) == [key]


def test_timestamp_is_the_current_time_in_utc() -> None:
    assert raw_store.utc_now().tzinfo == UTC


def test_bytes_are_saved_unchanged(store: RawStore, s3: BaseClient) -> None:
    body = FIXTURE.read_bytes()

    key = store.save("bootstrap-static", body)

    assert s3.get_object(Bucket=BUCKET, Key=key)["Body"].read() == body
    assert store.read_latest("bootstrap-static").body == body


def test_latest_response_is_read(
    store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    for day, body in ((2, b"second"), (3, b"third"), (1, b"first")):
        set_time(monkeypatch, datetime(2026, 11, day, tzinfo=UTC))
        store.save("fixtures", body)

    assert store.read_latest("fixtures").body == b"third"


def test_other_endpoints_are_not_read(store: RawStore) -> None:
    store.save("fixtures", b"fixtures")
    store.save("fixtures-extra", b"other")

    assert store.read_latest("fixtures").body == b"fixtures"


def test_latest_response_is_per_gameweek(store: RawStore) -> None:
    store.save("event-live", b"gameweek 1", gameweek=1)
    store.save("event-live", b"gameweek 10", gameweek=10)

    assert store.read_latest("event-live", gameweek=1).body == b"gameweek 1"
    with pytest.raises(RawStoreError, match="No raw response"):
        store.read_latest("event-live")


def test_latest_is_found_beyond_one_page_of_keys(
    store: RawStore, s3: BaseClient
) -> None:
    for number in range(1000):
        key = f"fixtures/20261101T000000{number:06}Z.json"
        s3.put_object(Bucket=BUCKET, Key=key, Body=b"old")
    s3.put_object(
        Bucket=BUCKET, Key="fixtures/20261102T000000000000Z.json", Body=b"newest"
    )

    assert store.read_latest("fixtures").body == b"newest"


@pytest.mark.parametrize("gameweek", [None, 7])
def test_latest_response_has_its_fetch_time(
    store: RawStore, monkeypatch: pytest.MonkeyPatch, gameweek: int | None
) -> None:
    moment = datetime(2026, 11, 30, 9, 5, 7, 42, tzinfo=UTC)
    set_time(monkeypatch, moment)
    store.save("event-live", b"{}", gameweek=gameweek)
    set_time(monkeypatch, datetime(2026, 12, 1, tzinfo=UTC))

    response = store.read_latest("event-live", gameweek=gameweek)

    assert response == RawResponse(body=b"{}", fetched_at=moment)


def test_key_without_a_timestamp_is_an_error(store: RawStore, s3: BaseClient) -> None:
    s3.put_object(Bucket=BUCKET, Key="fixtures/notes.json", Body=b"{}")

    with pytest.raises(RawStoreError, match="fixtures/notes.json"):
        store.read_latest("fixtures")


def test_reading_with_nothing_saved_is_an_error(store: RawStore) -> None:
    with pytest.raises(RawStoreError, match="No raw response saved under fixtures/"):
        store.read_latest("fixtures")


@pytest.mark.parametrize("endpoint", ["", "/fixtures", "fixtures/"])
def test_invalid_endpoint_is_rejected(store: RawStore, endpoint: str) -> None:
    with pytest.raises(ValueError, match="endpoint"):
        store.save(endpoint, b"{}")


@pytest.mark.parametrize("gameweek", [0, 39])
def test_invalid_gameweek_is_rejected(store: RawStore, gameweek: int) -> None:
    with pytest.raises(ValueError, match="gameweek"):
        store.save("event-live", b"{}", gameweek=gameweek)


@pytest.mark.parametrize("gameweek", [1, 38])
def test_first_and_last_gameweeks_are_accepted(store: RawStore, gameweek: int) -> None:
    store.save("event-live", b"{}", gameweek=gameweek)

    assert store.read_latest("event-live", gameweek=gameweek).body == b"{}"


def test_failed_save_raises_a_clear_error(
    store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("S3_BUCKET", "missing-bucket")

    with pytest.raises(RawStoreError, match="Could not save .*NoSuchBucket"):
        RawStore(S3Settings()).save("fixtures", b"{}")


def test_failed_read_raises_a_clear_error(
    s3: BaseClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("S3_BUCKET", "missing-bucket")

    with pytest.raises(RawStoreError, match="Could not read .*NoSuchBucket"):
        RawStore(S3Settings()).read_latest("fixtures")


@pytest.mark.parametrize("action", ["save", "read"])
def test_unreachable_s3_raises_a_clear_error(
    store: RawStore, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise EndpointConnectionError(endpoint_url="https://s3.test")

    monkeypatch.setattr("botocore.client.BaseClient._make_api_call", fail)

    with pytest.raises(RawStoreError, match=f"Could not {action} .*s3.test"):
        if action == "save":
            store.save("fixtures", b"{}")
        else:
            store.read_latest("fixtures")


def test_bucket_region_and_credentials_come_from_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, object]]] = []
    monkeypatch.setattr(
        "boto3.client",
        lambda service, **options: calls.append((service, options)),
    )

    RawStore(S3Settings())

    assert calls == [
        (
            "s3",
            {
                "region_name": REGION,
                "aws_access_key_id": "test-key-id",
                "aws_secret_access_key": "test-secret",
            },
        )
    ]


@pytest.mark.parametrize("name", SETTING_VALUES)
@pytest.mark.parametrize("value", [None, ""])
def test_missing_or_blank_setting_is_rejected(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str | None
) -> None:
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError, match=name.lower()):
        S3Settings(_env_file=None)


def test_secret_key_is_hidden_when_settings_are_printed() -> None:
    assert "test-secret" not in repr(S3Settings())
