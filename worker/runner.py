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

"""Runs periodic tasks while this process holds the worker's lease"""

import asyncio
import os
import socket
import uuid
from dataclasses import dataclass
from time import monotonic
from typing import Awaitable, Callable, Dict, Sequence

from loguru import logger

from libs.storage import Database
from services import leases

LEASE_NAME = "worker"
# long enough for the slowest task, so that no other worker takes over in the middle
LEASE_SECONDS = 300
TICK_SECONDS = 10


@dataclass(frozen=True)
class Task:
    """A piece of periodic work

    Attributes:
        name: what it is called in the log
        interval_seconds: how long to wait between runs
        run: does the work once
    """

    name: str
    interval_seconds: float
    run: Callable[[], Awaitable[None]]


async def run_tasks(
    database: Database,
    tasks: Sequence[Task],
    stop: asyncio.Event,
    tick_seconds: float = TICK_SECONDS,
) -> None:
    """Runs each task when it is due, for as long as this process holds the worker's
    lease, until stop is set

    A task that fails is logged and tried again at its next run. Of several workers on
    one database, one runs the tasks and the others wait to take over.

    Args:
        database: the database the lease is kept in
        tasks: the tasks to run
        stop: set to make the worker release the lease and return
        tick_seconds: how often to renew the lease and look for due tasks
    """
    holder = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"
    next_runs = {task.name: 0.0 for task in tasks}
    try:
        while not stop.is_set():
            if await leases.take_lease(database, LEASE_NAME, holder, LEASE_SECONDS):
                await _run_due_tasks(tasks, next_runs)
            await _wait(stop, tick_seconds)
    finally:
        await leases.release_lease(database, LEASE_NAME, holder)


async def _run_due_tasks(tasks: Sequence[Task], next_runs: Dict[str, float]) -> None:
    """Runs each task whose time has come, and sets when it is next due"""
    for task in tasks:
        if monotonic() < next_runs[task.name]:
            continue
        try:
            await task.run()
        except Exception:
            logger.exception(f"worker task {task.name} failed")
        next_runs[task.name] = monotonic() + task.interval_seconds


async def _wait(stop: asyncio.Event, seconds: float) -> None:
    """Waits the given seconds, or until stop is set"""
    try:
        await asyncio.wait_for(stop.wait(), timeout=seconds)
    except asyncio.TimeoutError:
        pass
