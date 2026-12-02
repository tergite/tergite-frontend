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

"""What the worker's retention limits delete, on each database: old decided requests and
the records of long-deleted projects"""

from datetime import timedelta

import pytest

from libs.storage import Database, generate_id
from services.auth import DeletedProject, delete_deleted_projects_before
from services.requests import (
    Request,
    RequestStatus,
    RequestType,
    delete_decided_before,
)
from services.schemas import SCHEMAS
from utils.date_time import datetime_to_zulu, get_utc_now

_CUTOFF = get_utc_now() - timedelta(days=30)


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    yield database
    await database.close()


async def test_only_requests_decided_before_the_cutoff_are_deleted(database):
    await database.insert_many(
        Request,
        [
            _get_request("old approved", RequestStatus.APPROVED, days_ago=40),
            _get_request("old rejected", RequestStatus.REJECTED, days_ago=40),
            _get_request("old pending", RequestStatus.PENDING, days_ago=40),
            _get_request("new approved", RequestStatus.APPROVED, days_ago=20),
        ],
    )

    deleted = await delete_decided_before(database, _CUTOFF)

    kept = await database.find(Request, sort=["reason"])
    assert deleted == 2
    assert [request.reason for request in kept] == ["new approved", "old pending"]


async def test_only_projects_deleted_before_the_cutoff_are_deleted(database):
    await database.insert_many(
        DeletedProject,
        [_get_deleted_project("old", days_ago=40), _get_deleted_project("new", 20)],
    )

    deleted = await delete_deleted_projects_before(database, _CUTOFF)

    kept = await database.find(DeletedProject)
    assert deleted == 1
    assert [project.name for project in kept] == ["new"]


def _get_request(reason: str, status: RequestStatus, days_ago: int) -> Request:
    """A request for QPU seconds last changed the given days ago"""
    return Request(
        resource_id=generate_id(),
        type=RequestType.PROJECT_QPU_SECONDS,
        reason=reason,
        metadata={"seconds": 60},
        requester_id=generate_id(),
        target_user_ids=[],
        status=status,
        updated_at=datetime_to_zulu(get_utc_now() - timedelta(days=days_ago)),
    )


def _get_deleted_project(name: str, days_ago: int) -> DeletedProject:
    """The record of a project deleted the given days ago"""
    return DeletedProject(
        id=generate_id(),
        name=name,
        admin_id=generate_id(),
        created_at=datetime_to_zulu(get_utc_now() - timedelta(days=days_ago)),
    )
