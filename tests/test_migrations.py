# This code is part of Tergite
#
# (C) Copyright Chalmers Next Labs AB 2026
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.
"""The migrations create exactly the tables SqlStore derives from the schemas"""

import asyncio
from datetime import datetime, timezone

from alembic import command

from libs.storage import Database
from services.jobs import Job
from services.schemas import SCHEMAS
from utils.migrations import get_alembic_config

_BEFORE_CHANGED_AT = "10532492776a"


def test_the_migrations_match_the_schemas(tmp_path):
    """Fails when a schema changed without a migration: `alembic revision --autogenerate`"""
    config = get_alembic_config(f"sqlite+aiosqlite:///{tmp_path}/mss.db")

    command.upgrade(config, "head")
    command.check(config)


def test_a_job_changed_before_the_upgrade_is_ordered_by_its_updated_at(tmp_path):
    database_url = f"sqlite+aiosqlite:///{tmp_path}/mss.db"
    config = get_alembic_config(database_url)
    command.upgrade(config, _BEFORE_CHANGED_AT)
    _insert_old_job(f"{tmp_path}/mss.db", "2026-01-02T03:04:05.678Z")

    command.upgrade(config, "head")

    job = asyncio.run(_get_job(database_url))
    assert job.changed_at == datetime(2026, 1, 2, 3, 4, 5, 678000, tzinfo=timezone.utc)


def _insert_old_job(path: str, updated_at: str) -> None:
    """Inserts a job row as a release before changed_at would have"""
    import sqlite3

    with sqlite3.connect(path) as connection:
        connection.execute(
            "INSERT INTO jobs (job_id, device, calibration_date, status, updated_at) "
            "VALUES ('j-1', 'Loke', '2026-01-01T00:00:00Z', 'pending', ?)",
            (updated_at,),
        )


async def _get_job(database_url: str) -> Job:
    """Gets the job the old release inserted"""
    database = Database(database_url, schemas=SCHEMAS)
    try:
        return await database.get(Job, "j-1")
    finally:
        await database.close()
