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

"""Writes what changed in jobs, devices and calibrations to JSON Lines files, pseudonymised,
for a shipper to send to a warehouse

Each source's rows are appended to `<directory>/<source>/<UTC date>.jsonl`, only ever to
today's file, so a shipper may take any earlier file as complete. docs/export.md is the
contract.
"""

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Sequence, Type

from libs.storage import Database, Schema
from services import auth, privacy
from services.calibration import DeviceCalibrationLog
from services.devices import Device
from services.jobs import Job, JobDeletion
from utils.date_time import get_utc_now

from .dtos import ExportCursor, JobRow

RowsGetter = Callable[[Database, List[Any]], Awaitable[List[Dict[str, Any]]]]


async def export_changes(database: Database, directory: Path, batch_size: int) -> None:
    """Writes every job, job deletion, device and calibration log changed since the last
    export to its source's file for today

    Args:
        database: the database MSS keeps its data in
        directory: the folder the sources' folders are in
        batch_size: the most records read and written at a time
    """
    await _export_source(
        database, directory, "jobs", Job, "job_id", _get_job_rows, batch_size
    )
    await _export_source(
        database,
        directory,
        "job_deletions",
        JobDeletion,
        "id",
        _get_deletion_rows,
        batch_size,
    )
    await _export_source(
        database, directory, "devices", Device, "name", _get_record_rows, batch_size
    )
    await _export_source(
        database,
        directory,
        "calibrations",
        DeviceCalibrationLog,
        "id",
        _get_record_rows,
        batch_size,
    )


def delete_old_files(
    directory: Path, keep_days: int, today: Optional[date] = None
) -> None:
    """Deletes the export's files older than keep_days

    Args:
        directory: the folder the sources' folders are in
        keep_days: how many days of files to keep, today's included
        today: the UTC date today; default: now's
    """
    today = today or get_utc_now().date()
    oldest_kept = today - timedelta(days=keep_days - 1)
    for path in directory.glob("*/*.jsonl"):
        try:
            file_date = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if file_date < oldest_kept:
            path.unlink()


async def _export_source(
    database: Database,
    directory: Path,
    source: str,
    schema: Type[Schema],
    key: str,
    get_rows: RowsGetter,
    batch_size: int,
) -> None:
    """Writes the source's records changed past its cursor, a batch at a time, moving the
    cursor after each batch is on disk"""
    cursor = await database.get(ExportCursor, source)
    while True:
        record_filter = {}
        if cursor is not None:
            record_filter = {
                "$or": [
                    {"changed_at": {"$gt": cursor.changed_at}},
                    {"changed_at": cursor.changed_at, key: {"$gt": cursor.last_key}},
                ]
            }
        records = await database.find(
            schema, record_filter, sort=["changed_at", key], limit=batch_size
        )
        if not records:
            return

        _append_rows(directory / source, await get_rows(database, records))
        last = records[-1]
        cursor = await database.update_one(
            ExportCursor,
            {"source": source},
            {"$set": {"changed_at": last.changed_at, "last_key": getattr(last, key)}},
            should_upsert=True,
        )
        if len(records) < batch_size:
            return


async def _get_job_rows(database: Database, jobs: List[Job]) -> List[Dict[str, Any]]:
    """The jobs' rows, naming each user and project by pseudonym unless the user is
    excluded from statistics"""
    user_ids = [job.user_id for job in jobs if job.user_id is not None]
    excluded_ids = await auth.find_excluded_user_ids(database, user_ids)
    rows = []
    for job in jobs:
        is_named = job.user_id is not None and job.user_id not in excluded_ids
        user = await _get_pseudonym(database, job.user_id) if is_named else None
        project = await _get_pseudonym(database, job.project_id) if is_named else None
        row = JobRow.from_job(job, user=user, project=project)
        rows.append(row.model_dump(mode="json"))
    return rows


async def _get_deletion_rows(
    database: Database, deletions: List[JobDeletion]
) -> List[Dict[str, Any]]:
    """The deletions' rows: which job, and when"""
    return [
        deletion.model_dump(mode="json", include={"job_id", "changed_at"})
        for deletion in deletions
    ]


async def _get_record_rows(
    database: Database, records: Sequence[Schema]
) -> List[Dict[str, Any]]:
    """The records' rows, whole but for their ids; they hold no personal data"""
    return [record.model_dump(mode="json", exclude={"id"}) for record in records]


async def _get_pseudonym(
    database: Database, subject_id: Optional[str]
) -> Optional[str]:
    """The subject's pseudonym, or None for no subject"""
    if subject_id is None:
        return None
    return await privacy.get_pseudonym(database, subject_id)


def _append_rows(folder: Path, rows: List[Dict[str, Any]]) -> None:
    """Appends the rows to the folder's file for today, and waits until they are on disk"""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{get_utc_now().date().isoformat()}.jsonl"
    with path.open("a", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row) + "\n")
        file.flush()
        os.fsync(file.fileno())
