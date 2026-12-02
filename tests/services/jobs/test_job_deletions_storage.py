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

"""Recording the jobs MSS deletes, on each database: only while the export is on"""

import pytest

from libs.storage import Database, generate_id
from services import jobs
from services.jobs import Job, JobDeletion, delete_jobs
from services.jobs import service as jobs_service
from services.schemas import SCHEMAS

_PROJECT_ID = generate_id()
_OTHER_PROJECT_ID = generate_id()


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    await database.insert_many(
        Job,
        [
            Job(
                job_id="j-1",
                device="Loke",
                calibration_date="d",
                project_id=_PROJECT_ID,
            ),
            Job(
                job_id="j-2",
                device="Loke",
                calibration_date="d",
                project_id=_PROJECT_ID,
            ),
            Job(
                job_id="j-3",
                device="Loke",
                calibration_date="d",
                project_id=_OTHER_PROJECT_ID,
            ),
        ],
    )
    yield database
    await database.close()


async def test_deleted_jobs_are_recorded_while_the_export_is_on(database, monkeypatch):
    monkeypatch.setattr(jobs_service, "_should_record_deletions", True)

    count = await delete_jobs(database, {"project_id": _PROJECT_ID})

    deletions = await database.find(JobDeletion, sort=["job_id"])
    assert count == 2
    assert [deletion.job_id for deletion in deletions] == ["j-1", "j-2"]
    assert all(deletion.expires_at > deletion.changed_at for deletion in deletions)
    assert [job.job_id for job in await database.find(Job)] == ["j-3"]


async def test_deleted_jobs_are_not_recorded_while_the_export_is_off(database):
    await delete_jobs(database, {"project_id": _PROJECT_ID})

    assert await database.count(JobDeletion) == 0


async def test_erasing_a_user_records_their_personal_projects_jobs(
    database, monkeypatch
):
    monkeypatch.setattr(jobs_service, "_should_record_deletions", True)

    await jobs.erase_user(
        database, generate_id(), personal_project_id=_OTHER_PROJECT_ID
    )

    deletions = await database.find(JobDeletion)
    assert [deletion.job_id for deletion in deletions] == ["j-3"]
