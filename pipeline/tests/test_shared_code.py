from pathlib import Path

from app import config

BACKEND_APP = Path(__file__).parents[2] / "backend" / "app"


def test_pipeline_imports_the_backend_code_from_this_repository() -> None:
    assert Path(config.__file__) == BACKEND_APP / "config.py"
