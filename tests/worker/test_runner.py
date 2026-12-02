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

"""The worker's runner: tasks run when due, by one worker of several"""

import asyncio
from typing import List

import pytest

from libs.storage import Database
from services.leases import SCHEMAS
from worker import Task, run_tasks

_TICK_SECONDS = 0.01


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    yield database
    await database.close()


async def test_a_task_runs_at_once_then_each_interval(database):
    runs: List[str] = []
    tasks = [
        _get_counting_task("often", interval_seconds=0, runs=runs),
        _get_counting_task("daily", interval_seconds=86400, runs=runs),
    ]

    await _run_for(database, tasks, seconds=0.2)

    assert runs.count("daily") == 1
    assert runs.count("often") > 1


async def test_a_failing_task_does_not_stop_the_others(database):
    runs: List[str] = []

    async def fail():
        raise RuntimeError("broken")

    tasks = [
        Task("broken", interval_seconds=0, run=fail),
        _get_counting_task("fine", interval_seconds=0, runs=runs),
    ]

    await _run_for(database, tasks, seconds=0.1)

    assert runs.count("fine") > 1


async def test_only_one_of_two_workers_runs_the_tasks(database):
    first_runs: List[str] = []
    second_runs: List[str] = []
    stop = asyncio.Event()

    await asyncio.gather(
        run_tasks(
            database,
            [_get_counting_task("t", 0, first_runs)],
            stop,
            tick_seconds=_TICK_SECONDS,
        ),
        run_tasks(
            database,
            [_get_counting_task("t", 0, second_runs)],
            stop,
            tick_seconds=_TICK_SECONDS,
        ),
        _set_after(stop, seconds=0.2),
    )

    assert sorted([len(first_runs) > 0, len(second_runs) > 0]) == [False, True]


async def test_a_stopped_worker_hands_over_at_once(database):
    first_runs: List[str] = []
    second_runs: List[str] = []

    await _run_for(database, [_get_counting_task("t", 0, first_runs)], seconds=0.05)
    await _run_for(database, [_get_counting_task("t", 0, second_runs)], seconds=0.05)

    assert first_runs
    assert second_runs


def _get_counting_task(name: str, interval_seconds: float, runs: List[str]) -> Task:
    """A task that adds its name to runs each time it runs"""

    async def count():
        runs.append(name)

    return Task(name, interval_seconds=interval_seconds, run=count)


async def _run_for(database: Database, tasks: List[Task], seconds: float) -> None:
    """Runs a worker on the tasks for the given seconds"""
    stop = asyncio.Event()
    await asyncio.gather(
        run_tasks(database, tasks, stop, tick_seconds=_TICK_SECONDS),
        _set_after(stop, seconds),
    )


async def _set_after(stop: asyncio.Event, seconds: float) -> None:
    """Sets stop after the given seconds"""
    await asyncio.sleep(seconds)
    stop.set()
