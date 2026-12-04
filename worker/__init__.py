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

"""The worker: MSS's periodic tasks, in a process of their own beside the server"""

import asyncio
import signal
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import List, Optional, Sequence

from loguru import logger

import settings
from libs.storage import Database
from services import auth, export, jobs, notices, privacy, requests
from services.external import bcc
from services.schemas import SCHEMAS
from utils.config import ExportConfig, RetentionConfig
from utils.crypto import load_private_key
from utils.date_time import get_utc_now

from .runner import Task, run_tasks

HOUR = 3600
DAY = 24 * HOUR

__all__ = ["Task", "get_tasks", "main", "run_tasks"]


def main() -> None:
    """Runs the worker until it is told to stop by SIGTERM or SIGINT"""
    asyncio.run(_run())


def get_tasks(
    database: Database,
    bcc_clients: Sequence[bcc.BccClient],
    retention: RetentionConfig,
    export_config: Optional[ExportConfig] = None,
) -> List[Task]:
    """Gets the tasks the config asks for; finishing erasures is always one

    Args:
        database: the database MSS keeps its data in
        bcc_clients: the clients of every backend
        retention: how long MSS keeps what it no longer needs
        export_config: where and how often to export; None for no export

    Returns:
        the tasks
    """
    tasks = [
        Task(
            "finish erasures",
            interval_seconds=HOUR,
            run=partial(privacy.finish_erasures, database, bcc_clients),
        )
    ]
    if retention.inactive_user_days is not None:
        tasks.append(
            Task(
                "warn inactive users",
                interval_seconds=DAY,
                run=partial(
                    privacy.warn_inactive_users,
                    database,
                    inactive_days=retention.inactive_user_days,
                    warning_days=retention.inactive_warning_days,
                ),
            )
        )
        tasks.append(
            Task(
                "erase inactive users",
                interval_seconds=DAY,
                run=partial(
                    privacy.erase_inactive_users,
                    database,
                    inactive_days=retention.inactive_user_days,
                    warning_days=retention.inactive_warning_days,
                    bcc_clients=bcc_clients,
                ),
            )
        )
    if retention.decided_request_days is not None:
        tasks.append(
            Task(
                "delete decided requests",
                interval_seconds=DAY,
                run=partial(
                    _delete_decided_requests, database, retention.decided_request_days
                ),
            )
        )
    if retention.deleted_project_days is not None:
        tasks.append(
            Task(
                "delete deleted projects",
                interval_seconds=DAY,
                run=partial(
                    _delete_deleted_projects, database, retention.deleted_project_days
                ),
            )
        )
    if export_config is not None:
        directory = Path(export_config.directory)
        tasks.append(
            Task(
                "export",
                interval_seconds=export_config.interval_seconds,
                run=partial(
                    export.export_changes,
                    database,
                    directory,
                    batch_size=export_config.batch_size,
                ),
            )
        )
        tasks.append(
            Task(
                "delete old export files",
                interval_seconds=HOUR,
                run=partial(
                    _delete_old_export_files, directory, export_config.keep_days
                ),
            )
        )
    return tasks


async def _run() -> None:
    """Opens what the tasks need, runs them until a stop signal, then closes it all"""
    stop = asyncio.Event()
    _stop_on_signals(stop)
    private_key = load_private_key(
        settings.PRIVATE_KEY_FILE, password=settings.CONFIG.private_key_password
    )
    await bcc.create_clients(settings.CONFIG.backends, private_key=private_key)
    database = Database(settings.CONFIG.database.full_url, schemas=SCHEMAS)
    await database.setup()
    await jobs.on_startup(
        private_key=private_key,
        qpu_seconds_low_threshold=settings.CONFIG.projects.qpu_seconds_low_threshold,
        should_record_deletions=settings.CONFIG.export is not None,
    )
    await notices.on_startup(
        database,
        conf=settings.CONFIG.notices,
        is_email_enabled=settings.CONFIG.email is not None,
    )
    tasks = get_tasks(
        database,
        bcc.get_clients(),
        settings.CONFIG.retention,
        export_config=settings.CONFIG.export,
    )
    logger.info(f"Tergite MSS worker started: {[task.name for task in tasks]}")
    try:
        await run_tasks(database, tasks, stop)
    finally:
        await bcc.close_clients()
        await database.close()
        logger.info("Tergite MSS worker stopped")


async def _delete_decided_requests(database: Database, days: int) -> None:
    """Deletes the requests decided more than the given days ago"""
    before = get_utc_now() - timedelta(days=days)
    await requests.delete_decided_before(database, before)


async def _delete_deleted_projects(database: Database, days: int) -> None:
    """Deletes the records of projects deleted more than the given days ago"""
    before = get_utc_now() - timedelta(days=days)
    await auth.delete_deleted_projects_before(database, before)


async def _delete_old_export_files(directory: Path, keep_days: int) -> None:
    """Deletes the export's files older than keep_days"""
    export.delete_old_files(directory, keep_days)


def _stop_on_signals(stop: asyncio.Event) -> None:
    """Sets stop on SIGTERM or SIGINT"""
    loop = asyncio.get_running_loop()
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(signal_number, stop.set)
        except NotImplementedError:
            # Windows' event loops take no signal handlers
            signal.signal(signal_number, lambda *_: loop.call_soon_threadsafe(stop.set))
