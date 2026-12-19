"""One-command verification on the repository's disposable PostgreSQL 16."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
PORT = os.environ.get("CRM_TEST_PORT", "25460")
DATABASE_URL = f"postgresql+psycopg://crm@127.0.0.1:{PORT}/crm_test"
PSYCOPG_DSN = f"postgresql://crm@127.0.0.1:{PORT}/crm_test"


def run(command: list[str], env: dict[str, str], check: bool = True) -> int:
    shown = ["python" if part == sys.executable else part for part in command]
    print("COMMAND: " + " ".join(shown), flush=True)
    completed = subprocess.run(command, cwd=ROOT, env=env)
    if completed.returncode != 0 and check:
        raise SystemExit(completed.returncode)
    return completed.returncode


def wait_for_server() -> str:
    last_error: Exception | None = None
    for _ in range(30):
        try:
            with psycopg.connect(PSYCOPG_DSN, connect_timeout=3) as connection:
                version = connection.execute("SELECT version()").fetchone()[0]
                version_num = int(connection.execute("SHOW server_version_num").fetchone()[0])
            if 160000 <= version_num < 170000:
                return version
            raise SystemExit(f"Expected PostgreSQL 16, server reports: {version}")
        except psycopg.OperationalError as exc:
            last_error = exc
            time.sleep(1)
    raise SystemExit(f"PostgreSQL 16 container did not become reachable: {last_error}")


def main() -> int:
    env = os.environ.copy()
    env["CRM_DATABASE_URL"] = DATABASE_URL
    env["CRM_AUTO_CREATE"] = "0"
    env["PYTHONIOENCODING"] = "utf-8"
    print(f"STARTUP: docker compose up -d --wait db (image pgvector/pgvector:pg16, host port {PORT} -> container 5432)")
    run(["docker", "compose", "up", "-d", "--wait", "db"], env=env)
    try:
        print(f"PG_VERSION: {wait_for_server()}")
        run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env)
        run([sys.executable, "-m", "alembic", "current"], env=env)
        code = run(
            [sys.executable, "-m", "pytest", "--no-header", "-q", "-p", "no:asyncio"],
            env=env,
            check=False,
        )
        print(f"EXIT={code}")
        return code
    finally:
        run(["docker", "compose", "down", "-v"], env=env, check=False)


if __name__ == "__main__":
    raise SystemExit(main())
