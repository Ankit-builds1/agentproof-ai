"""Start AP-05 with an isolated database for the browser suite."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from alembic import command
from alembic.config import Config

from agentproof.api.main import create_app


def main() -> None:
    artifacts = Path(".artifacts")
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=artifacts, prefix="dashboard-") as directory:
        database = Path(directory) / "smoke.sqlite3"
        url = f"sqlite:///{database.as_posix()}"
        os.environ["AGENTPROOF_DATABASE_URL"] = url
        command.upgrade(Config("alembic.ini"), "head")
        app = create_app(url, os.environ["AGENTPROOF_API_TOKEN"])
        uvicorn.run(app, host="127.0.0.1", port=8210, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
