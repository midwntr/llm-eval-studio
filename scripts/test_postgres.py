"""Run the P02 test suite against a temporary real PostgreSQL via pgserver."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile

import pgserver


def main() -> int:
    server = pgserver.get_server(tempfile.mkdtemp(prefix="evalstudio-pg-"))
    try:
        uri = server.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
        print(f"PostgreSQL test server: {uri.split('?')[0]}")
        env = {**os.environ, "EVAL_DATABASE_URL": uri}
        return subprocess.call([sys.executable, "-m", "pytest", *sys.argv[1:]], env=env)
    finally:
        server.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
