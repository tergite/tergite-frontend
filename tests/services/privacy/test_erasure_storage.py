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

"""Erasing a user, on each database: nothing docs/privacy.md lists for them is left"""

import pytest

from libs.storage import Database, generate_id
from services.auth import (
    AppToken,
    DeletedProject,
    Project,
    User,
    ensure_roles,
    get_personal_project_id,
)
from services.jobs import Job
from services.notices import Notice, NoticePreferences, NoticeTypeId, RefType
from services.privacy import (
    Erasure,
    Pseudonym,
    UserAdministersProjectsError,
    erase_user,
    get_pseudonym,
)
from services.requests import Request, RequestStatus, RequestType
from services.requests.dtos import CreateProjectMetadata
from services.schemas import SCHEMAS
from tests._utils.bcc import FakeBccClient
from utils.exc import BccHttpError, NotFoundError, ServiceUnavailableError

_USER_ID = generate_id()
_USER_EMAIL = "ann.doe@example.com"
_OTHER_ID = generate_id()
_OTHER_EMAIL = "bob.doe@example.com"
_PERSONAL_PROJECT_ID = get_personal_project_id(_USER_ID)
_SHARED_PROJECT_ID = generate_id()


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    await ensure_roles(database)
    yield database
    await database.close()


@pytest.fixture
async def seeded_database(database):
    """A database where the user, and another, have one of everything"""
    await database.insert_many(
        User,
        [User(id=_USER_ID, email=_USER_EMAIL), User(id=_OTHER_ID, email=_OTHER_EMAIL)],
    )
    await database.insert_many(
        Project,
        [
            Project(
                id=_PERSONAL_PROJECT_ID,
                name="ann.doe (personal)",
                admin_id=_USER_ID,
                user_ids=[_USER_ID],
                is_personal=True,
            ),
            Project(
                id=_SHARED_PROJECT_ID,
                name="shared",
                admin_id=_OTHER_ID,
                user_ids=[_OTHER_ID, _USER_ID],
            ),
        ],
    )
    await database.insert_many(
        DeletedProject,
        [
            DeletedProject(
                id=generate_id(), name="theirs", admin_id=_USER_ID, user_ids=[_USER_ID]
            ),
            DeletedProject(
                id=generate_id(),
                name="joined",
                admin_id=_OTHER_ID,
                user_ids=[_OTHER_ID, _USER_ID],
            ),
        ],
    )
    await database.insert_many(
        AppToken,
        [
            _get_app_token(_USER_ID, _SHARED_PROJECT_ID),
            _get_app_token(_USER_ID, _PERSONAL_PROJECT_ID),
            _get_app_token(_OTHER_ID, _SHARED_PROJECT_ID),
        ],
    )
    await database.insert_many(
        Job,
        [
            _get_job(_USER_ID, _PERSONAL_PROJECT_ID),
            _get_job(_USER_ID, _SHARED_PROJECT_ID),
            _get_job(_OTHER_ID, _SHARED_PROJECT_ID),
        ],
    )
    made_request = _get_request(_USER_ID, approver_id=None)
    decided_request = _get_request(_OTHER_ID, approver_id=_USER_ID)
    await database.insert_many(
        Request,
        [
            made_request,
            decided_request,
            _get_create_project_request(RequestStatus.PENDING),
            _get_create_project_request(RequestStatus.APPROVED),
        ],
    )
    await database.insert_many(
        Notice,
        [
            _get_notice(user_id=_USER_ID),
            _get_notice(user_id=_OTHER_ID, ref_id=made_request.id),
            _get_notice(user_id=_OTHER_ID, ref_id=decided_request.id),
            _get_notice(user_id=None, created_by=_USER_ID, dismissed_by=[_USER_ID]),
            _get_notice(user_id=_OTHER_ID),
        ],
    )
    await database.insert(NoticePreferences, NoticePreferences(user_id=_USER_ID))
    await get_pseudonym(database, _USER_ID)
    await get_pseudonym(database, _PERSONAL_PROJECT_ID)
    await get_pseudonym(database, _OTHER_ID)
    yield database


async def test_an_erased_user_leaves_no_personal_data(seeded_database):
    database = seeded_database

    await erase_user(database, _USER_ID, [])

    assert [user.id for user in await database.find(User)] == [_OTHER_ID]
    assert await database.find(AppToken, {"user_id": _USER_ID}) == []
    assert await database.count(AppToken) == 1
    assert [project.id for project in await database.find(Project)] == [
        _SHARED_PROJECT_ID
    ]
    shared_project = await database.get(Project, _SHARED_PROJECT_ID)
    assert shared_project.user_ids == [_OTHER_ID]
    deleted_projects = await database.find(DeletedProject)
    assert [project.name for project in deleted_projects] == ["joined"]
    assert deleted_projects[0].user_ids == [_OTHER_ID]
    assert await database.count(Job, {"project_id": _PERSONAL_PROJECT_ID}) == 0
    assert await database.count(Job, {"user_id": _USER_ID}) == 0
    assert await database.count(Notice) == 2
    assert await database.count(Notice, {"dismissed_by": _USER_ID}) == 0
    assert await database.count(Notice, {"created_by": _USER_ID}) == 0
    assert await database.count(NoticePreferences) == 0
    assert [pseudonym.subject_id for pseudonym in await database.find(Pseudonym)] == [
        _OTHER_ID
    ]


async def test_an_erased_users_job_on_a_shared_project_is_kept_without_them(
    seeded_database,
):
    database = seeded_database

    await erase_user(database, _USER_ID, [])

    jobs = await database.find(Job, {"project_id": _SHARED_PROJECT_ID})
    stripped = [job for job in jobs if job.user_id is None]
    assert len(jobs) == 2
    assert len(stripped) == 1
    assert stripped[0].source is None
    assert stripped[0].result is None
    assert stripped[0].download_url is None
    assert stripped[0].access_token is None


async def test_an_erased_user_is_stripped_from_others_requests(seeded_database):
    database = seeded_database

    await erase_user(database, _USER_ID, [])

    decided = await database.find_one(
        Request, {"type": RequestType.PROJECT_QPU_SECONDS}
    )
    creations = await database.find(Request, {"type": RequestType.CREATE_PROJECT})
    assert await database.count(Request) == 2
    assert await database.count(Request, {"target_user_ids": _USER_ID}) == 0
    assert decided.approver_id is None
    assert decided.approver_name is None
    assert [request.status for request in creations] == [RequestStatus.APPROVED]
    approved_creation = creations[0]
    assert approved_creation.metadata.admin_email == ""
    assert approved_creation.metadata.user_emails == [_OTHER_EMAIL]


async def test_an_erasure_is_recorded_complete(seeded_database):
    await erase_user(seeded_database, _USER_ID, [])

    erasure = await seeded_database.get(Erasure, _USER_ID)

    assert erasure.completed_at is not None


async def test_repeating_an_erasure_succeeds(seeded_database):
    await erase_user(seeded_database, _USER_ID, [])

    await erase_user(seeded_database, _USER_ID, [])

    assert await seeded_database.get(User, _USER_ID) is None


async def test_an_unknown_user_cannot_be_erased(database):
    with pytest.raises(NotFoundError):
        await erase_user(database, generate_id(), [])


async def test_an_admin_of_a_shared_project_is_not_erased(seeded_database):
    database = seeded_database
    await database.update_one(
        Project, {"id": _SHARED_PROJECT_ID}, {"$set": {"admin_id": _USER_ID}}
    )

    with pytest.raises(UserAdministersProjectsError) as error:
        await erase_user(database, _USER_ID, [])

    assert error.value.project_names == ["shared"]
    assert await database.get(User, _USER_ID) is not None
    assert await database.get(Erasure, _USER_ID) is None


async def test_each_backend_is_asked_to_erase_the_user(seeded_database):
    loke = FakeBccClient("Loke")
    pingu = FakeBccClient("Pingu", error=BccHttpError(404, "user not found"))

    await erase_user(seeded_database, _USER_ID, [loke, pingu])

    erasure = await seeded_database.get(Erasure, _USER_ID)
    assert loke.deleted_user_ids == [(_USER_ID, True)]
    assert pingu.deleted_user_ids == [(_USER_ID, True)]
    assert erasure.pending_backends == []
    assert erasure.completed_at is not None


async def test_an_unreachable_backend_is_asked_again_on_repeat(seeded_database):
    loke = FakeBccClient("Loke")
    pingu = FakeBccClient("Pingu", error=ServiceUnavailableError("down"))

    await erase_user(seeded_database, _USER_ID, [loke, pingu])
    pending = await seeded_database.get(Erasure, _USER_ID)
    pingu.error = None
    await erase_user(seeded_database, _USER_ID, [loke, pingu])
    completed = await seeded_database.get(Erasure, _USER_ID)

    assert await seeded_database.get(User, _USER_ID) is None
    assert pending.pending_backends == ["Pingu"]
    assert pending.completed_at is None
    assert loke.deleted_user_ids == [(_USER_ID, True)]
    assert len(pingu.deleted_user_ids) == 2
    assert completed.pending_backends == []
    assert completed.completed_at is not None


def _get_app_token(user_id: str, project_id: str) -> AppToken:
    """An app token of the user on the project"""
    return AppToken(
        title="t",
        project_id=project_id,
        lifespan_seconds=3600,
        token=generate_id(),
        user_id=user_id,
    )


def _get_job(user_id: str, project_id: str) -> Job:
    """A finished job of the user on the project, with its circuits and results"""
    return Job(
        device="Loke",
        calibration_date="2026-12-01T00:00:00Z",
        user_id=user_id,
        project_id=project_id,
        status="successful",
        source={
            "shots": 10,
            "circuits": [{"name": "bell", "qasm": "OPENQASM 3;"}],
        },
        result={"memory": [["0x0"]]},
        download_url="http://loke/logfiles/1",
        access_token="secret",
    )


def _get_request(requester_id: str, approver_id: str | None) -> Request:
    """A request for QPU seconds on the shared project, decided by the approver if any"""
    return Request(
        resource_id=_SHARED_PROJECT_ID,
        type=RequestType.PROJECT_QPU_SECONDS,
        reason="more please",
        metadata={"seconds": 60},
        requester_id=requester_id,
        requester_name="someone",
        target_user_ids=[_OTHER_ID, _USER_ID],
        status=RequestStatus.APPROVED if approver_id else RequestStatus.PENDING,
        approver_id=approver_id,
        approver_name="ann.doe" if approver_id else None,
    )


def _get_create_project_request(status: RequestStatus) -> Request:
    """Another user's request for a project naming the user by email"""
    return Request(
        resource_id=_OTHER_ID,
        type=RequestType.CREATE_PROJECT,
        reason="for my thesis",
        metadata=CreateProjectMetadata(
            name="thesis",
            admin_email=_USER_EMAIL.upper(),
            user_emails=[_OTHER_EMAIL, _USER_EMAIL],
        ),
        requester_id=_OTHER_ID,
        target_user_ids=[],
        status=status,
    )


def _get_notice(
    user_id: str | None,
    ref_id: str | None = None,
    created_by: str | None = None,
    dismissed_by: tuple = (),
) -> Notice:
    """A notice to the user, or to everyone if None, about the request if any; a custom
    one if someone wrote it"""
    return Notice(
        type=NoticeTypeId.CUSTOM_BROADCAST
        if created_by
        else NoticeTypeId.PROJECT_ACCESS_APPROVED,
        title="t",
        body="b",
        user_id=user_id,
        ref_type=RefType.PROJECT if ref_id else None,
        ref_id=ref_id,
        created_by=created_by,
        dismissed_by=list(dismissed_by),
    )
