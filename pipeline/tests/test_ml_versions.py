from datetime import date

from ml import model
from ml.versions import ACTIVE, VERSIONS


def test_the_active_version_is_registered() -> None:
    assert ACTIVE in VERSIONS


def test_v1_is_registered() -> None:
    v1 = VERSIONS["v1"]

    assert (v1.name, v1.released_on) == ("v1", date(2026, 12, 19))
    assert (v1.train, v1.predict) == (model.train, model.predict)


def test_each_version_is_registered_under_its_own_name() -> None:
    assert all(name == version.name for name, version in VERSIONS.items())
