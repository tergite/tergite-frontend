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

"""The export, on each database: what it writes, where, and that it writes each change once"""

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List

import pytest

from libs.storage import Database, generate_id
from services.auth import User, ensure_roles
from services.devices import Device
from services.export import ExportCursor, JobRow, delete_old_files, export_changes
from services.export import service as export_service
from services.jobs import Job, JobDeletion
from services.privacy import Pseudonym
from services.schemas import SCHEMAS
from tests._utils.fixtures import load_json_fixture
from utils.date_time import get_utc_now

_USER_ID = generate_id()
_PROJECT_ID = generate_id()
_DEVICES = load_json_fixture("device_list.json")


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    await ensure_roles(database)
    await database.insert(User, User(id=_USER_ID, email="ann.doe@example.com"))
    yield database
    await database.close()


async def test_a_job_row_holds_what_it_did_and_never_who_it_was(database, tmp_path):
    await database.insert(Job, _get_job("j-1", user_id=_USER_ID))

    await export_changes(database, tmp_path, batch_size=10)

    rows = _read_rows(tmp_path, "jobs")
    pseudonyms = {
        item.subject_id: item.pseudonym for item in await database.find(Pseudonym)
    }
    assert len(rows) == 1
    assert set(rows[0]) == set(JobRow.model_fields)
    assert rows[0]["user"] == pseudonyms[_USER_ID]
    assert rows[0]["project"] == pseudonyms[_PROJECT_ID]
    assert rows[0]["shots"] == 10
    assert rows[0]["circuit_count"] == 1
    assert _USER_ID not in json.dumps(rows)
    assert "OPENQASM" not in json.dumps(rows)


async def test_a_job_of_a_user_excluded_from_statistics_names_no_one(
    database, tmp_path
):
    await database.update_one(
        User, {"id": _USER_ID}, {"$set": {"is_excluded_from_statistics": True}}
    )
    await database.insert(Job, _get_job("j-1", user_id=_USER_ID))

    await export_changes(database, tmp_path, batch_size=10)

    rows = _read_rows(tmp_path, "jobs")
    assert (rows[0]["user"], rows[0]["project"]) == (None, None)
    assert await database.count(Pseudonym) == 0


async def test_each_change_is_written_once(database, tmp_path):
    await database.insert(Job, _get_job("j-1", user_id=_USER_ID))
    await export_changes(database, tmp_path, batch_size=10)
    await export_changes(database, tmp_path, batch_size=10)
    await database.update_one(
        Job,
        {"job_id": "j-1"},
        {"$set": {"status": "successful", "changed_at": get_utc_now()}},
    )

    await export_changes(database, tmp_path, batch_size=10)

    rows = _read_rows(tmp_path, "jobs")
    assert [row["status"] for row in rows] == ["pending", "successful"]


async def test_records_changed_at_the_same_time_are_each_written_once(
    database, tmp_path
):
    changed_at = get_utc_now()
    await database.insert_many(
        Job,
        [_get_job(f"j-{index}", changed_at=changed_at) for index in range(5)],
    )

    await export_changes(database, tmp_path, batch_size=2)

    rows = _read_rows(tmp_path, "jobs")
    assert sorted(row["job_id"] for row in rows) == [f"j-{index}" for index in range(5)]


async def test_the_cursor_holds_while_writing_fails(database, tmp_path, monkeypatch):
    await database.insert(Job, _get_job("j-1"))

    def fail(*_):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(export_service, "_append_rows", fail)
        with pytest.raises(OSError):
            await export_changes(database, tmp_path, batch_size=10)
    await export_changes(database, tmp_path, batch_size=10)

    assert [row["job_id"] for row in _read_rows(tmp_path, "jobs")] == ["j-1"]


async def test_deletions_devices_and_calibrations_are_written(database, tmp_path):
    await database.insert(
        JobDeletion,
        JobDeletion(job_id="j-9", expires_at=get_utc_now() + timedelta(days=30)),
    )
    await database.insert(Device, Device(**_DEVICES[0], id=generate_id()))

    await export_changes(database, tmp_path, batch_size=10)

    assert [row["job_id"] for row in _read_rows(tmp_path, "job_deletions")] == ["j-9"]
    assert set(_read_rows(tmp_path, "job_deletions")[0]) == {"job_id", "changed_at"}
    assert [row["name"] for row in _read_rows(tmp_path, "devices")] == [
        _DEVICES[0]["name"]
    ]
    assert await database.count(ExportCursor) == 2


def test_files_older_than_kept_are_deleted(tmp_path):
    folder = tmp_path / "jobs"
    folder.mkdir()
    for name in ("2026-11-20.jsonl", "2026-11-26.jsonl", "2026-12-02.jsonl", "notes"):
        (folder / name).write_text("")

    delete_old_files(tmp_path, keep_days=7, today=date(2026, 12, 2))

    assert sorted(path.name for path in folder.iterdir()) == [
        "2026-11-26.jsonl",
        "2026-12-02.jsonl",
        "notes",
    ]


def _get_job(job_id: str, user_id: str = None, changed_at=None) -> Job:
    """A pending job of the user on the test project, with its circuits"""
    return Job(
        job_id=job_id,
        device="Loke",
        calibration_date="2026-12-01T00:00:00Z",
        user_id=user_id,
        project_id=_PROJECT_ID,
        source={"shots": 10, "circuits": [{"name": "bell", "qasm": "OPENQASM 3;"}]},
        changed_at=changed_at or get_utc_now(),
    )


def _read_rows(directory: Path, source: str) -> List[Dict[str, Any]]:
    """The rows written for the source, across its files, in order"""
    rows = []
    for path in sorted((directory / source).glob("*.jsonl")):
        rows.extend(json.loads(line) for line in path.read_text().splitlines())
    return rows
