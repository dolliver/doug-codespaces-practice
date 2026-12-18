"""Tiny migration runner.

Each file in `migrations/versions/` defines `revision` and `upgrade(conn)`.
Applied revisions are stored in the `schema_version` table.

    python -m app.core.migrate
"""

import importlib.util
import logging
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.db import engine as default_engine

VERSIONS_DIR = Path(__file__).resolve().parents[2] / "migrations" / "versions"
logger = logging.getLogger("ledgerly.migrate")


# Imports every migration file in migrations/versions whose name starts with a digit, in sorted filename order.
# Files are loaded by path because the versions directory is not an importable package name.
def _load_versions():
    modules = []
    for path in sorted(VERSIONS_DIR.glob("[0-9]*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    return modules


# Applies all not-yet-recorded migrations inside a single transaction and returns the revisions applied now.
# Applied revisions are tracked in the schema_version table (created on demand), so reruns are no-ops.
def migrate(engine: Engine = default_engine) -> list[str]:
    applied_now = []
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS schema_version (revision TEXT PRIMARY KEY)"))
        applied = {r[0] for r in conn.execute(text("SELECT revision FROM schema_version"))}
        for module in _load_versions():
            if module.revision in applied:
                continue
            logger.info("applying %s", module.revision)
            module.upgrade(conn)
            conn.execute(text("INSERT INTO schema_version (revision) VALUES (:r)"), {"r": module.revision})
            applied_now.append(module.revision)
    return applied_now


if __name__ == "__main__":
    logging.basicConfig(level="INFO")
    done = migrate()
    print("applied:", ", ".join(done) if done else "nothing to do")
