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
from typing import List

from loguru import logger

import settings
from libs.storage import Database
from services.schemas import SCHEMAS

from .runner import Task, run_tasks

__all__ = ["Task", "main", "run_tasks"]


def main() -> None:
    """Runs the worker until it is told to stop by SIGTERM or SIGINT"""
    asyncio.run(_run())


async def _run() -> None:
    """Opens what the tasks need, runs them until a stop signal, then closes it all"""
    stop = asyncio.Event()
    _stop_on_signals(stop)
    database = Database(settings.CONFIG.database.full_url, schemas=SCHEMAS)
    await database.setup()
    logger.info("Tergite MSS worker started")
    try:
        await run_tasks(database, _get_tasks(database), stop)
    finally:
        await database.close()
        logger.info("Tergite MSS worker stopped")


def _get_tasks(database: Database) -> List[Task]:
    """Gets the tasks the config asks for"""
    return []


def _stop_on_signals(stop: asyncio.Event) -> None:
    """Sets stop on SIGTERM or SIGINT"""
    loop = asyncio.get_running_loop()
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(signal_number, stop.set)
        except NotImplementedError:
            # Windows' event loops take no signal handlers
            signal.signal(signal_number, lambda *_: loop.call_soon_threadsafe(stop.set))
