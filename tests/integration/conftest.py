from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy.engine import URL


@pytest.fixture
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Config, str]:
    url = URL.create("sqlite", database=str(tmp_path / "agentproof.sqlite3")).render_as_string()
    monkeypatch.setenv("AGENTPROOF_DATABASE_URL", url)
    project = Path(__file__).resolve().parents[2]
    config = Config(str(project / "alembic.ini"))
    return config, url
