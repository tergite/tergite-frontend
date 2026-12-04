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

"""Pseudonyms for users and projects, and erasing a user"""

import secrets
from datetime import timedelta
from typing import Sequence

from loguru import logger

from libs.storage import Database, DuplicateKeyError, Id
from services import auth, jobs, notices, requests
from services.auth import AppTokenQuery, ProjectQuery, User
from services.external.bcc import BccClient
from services.jobs import JobQuery
from services.notices import AccountInactivityContext, NoticeQuery, NoticeTypeId
from utils.date_time import get_utc_now
from utils.exc import BccHttpError, NotFoundError, ServiceUnavailableError

from .dtos import Erasure, Pseudonym, UserData
from .exc import UserAdministersProjectsError

PSEUDONYM_BYTES = 16


async def get_user_data(database: Database, user: User) -> UserData:
    """Gets everything MSS holds about the user, for them to download

    Args:
        database: the database MSS keeps its data in
        user: the user

    Returns:
        their profile, projects, app tokens, jobs, requests, notices and preferences
    """
    user_id = str(user.id)
    return UserData.from_records(
        user,
        projects=await auth.find_projects(database, ProjectQuery(), member_id=user_id),
        app_tokens=await auth.find_app_tokens(database, user_id, AppTokenQuery()),
        jobs=await jobs.get_latest_many(
            database, JobQuery(), user_id=user_id, sort=["-created_at"]
        ),
        requests=await requests.get_many(database, user_id, role="requester"),
        notices=await notices.find_many(
            database,
            NoticeQuery(user_id=user_id, should_include_dismissed=True),
            sort=["-created_at"],
        ),
        email_preferences=await notices.get_email_preferences(database, user_id),
    )


async def erase_user(
    database: Database, user_id: Id, bcc_clients: Sequence[BccClient]
) -> None:
    """Erases the user from MSS and its backends: everything docs/privacy.md lists for
    them is deleted, or stripped of them where another user or project needs the record

    An erasure is recorded before it starts, with the backends still to tell. Repeating
    it finishes one cut short, and tells the backends that could not be reached.

    Args:
        database: the database MSS keeps its data in
        user_id: the id of the user
        bcc_clients: the clients of every backend MSS is configured with

    Raises:
        NotFoundError: there is no such user, and none was being erased
        UserAdministersProjectsError: the user administers projects other than their
            personal one, which must be transferred first
    """
    user = await auth.get_user(database, user_id)
    if user is None:
        await _erase_on_backends(database, user_id, bcc_clients)
        return

    await _check_no_projects_administered(database, user_id)
    await database.update_one(
        Erasure,
        {"user_id": user_id},
        {
            "$setOnInsert": {
                "requested_at": get_utc_now(),
                "pending_backends": [client.name for client in bcc_clients],
            }
        },
        should_upsert=True,
    )
    personal_project_id = auth.get_personal_project_id(user_id)
    request_ids = await requests.find_ids_naming_user(database, user_id, user.email)
    await notices.erase_user(database, user_id, request_ids)
    await requests.erase_user(database, user_id, user.email)
    await jobs.erase_user(database, user_id, personal_project_id)
    await delete_pseudonyms(database, [user_id, personal_project_id])
    # the user goes last, as a repeat looks them up to know what is left to do
    await auth.erase_user(database, user_id)
    await _erase_on_backends(database, user_id, bcc_clients)


async def finish_erasures(database: Database, bcc_clients: Sequence[BccClient]) -> None:
    """Finishes every erasure cut short or missed by a backend, by repeating it

    Args:
        database: the database MSS keeps its data in
        bcc_clients: the clients of every backend MSS is configured with
    """
    for erasure in await database.find(Erasure, {"completed_at": None}):
        await _erase_logging_refusal(database, erasure.user_id, bcc_clients)


async def warn_inactive_users(
    database: Database, inactive_days: int, warning_days: int
) -> None:
    """Warns, by a notice and its email, each user who will be erased in warning_days for
    their inactivity, unless they were warned since they were last active

    Args:
        database: the database MSS keeps its data in
        inactive_days: the days of inactivity after which a user is erased
        warning_days: how many days ahead of the erasure the warning comes
    """
    now = get_utc_now()
    inactive_since = now - timedelta(days=inactive_days - warning_days)
    for user in await auth.find_inactive_users(database, inactive_since):
        warned_at = await notices.get_last_notice_time(
            database, user.id, NoticeTypeId.ACCOUNT_INACTIVE
        )
        if warned_at is not None and warned_at > user.last_active_at:
            continue
        erasure_date = now + timedelta(days=warning_days)
        await notices.create_system_notice(
            database,
            user_ids=[user.id],
            notice_type=NoticeTypeId.ACCOUNT_INACTIVE,
            context=AccountInactivityContext(
                last_active_date=user.last_active_at.date().isoformat(),
                erasure_date=erasure_date.date().isoformat(),
            ),
        )


async def erase_inactive_users(
    database: Database,
    inactive_days: int,
    warning_days: int,
    bcc_clients: Sequence[BccClient],
) -> None:
    """Erases each user inactive for inactive_days who was warned warning_days ago or more

    A user never warned is left for warn_inactive_users, so no one is erased unwarned.

    Args:
        database: the database MSS keeps its data in
        inactive_days: the days of inactivity after which a user is erased
        warning_days: the days a user must have been warned for
        bcc_clients: the clients of every backend MSS is configured with
    """
    now = get_utc_now()
    inactive_since = now - timedelta(days=inactive_days)
    for user in await auth.find_inactive_users(database, inactive_since):
        warned_at = await notices.get_last_notice_time(
            database, user.id, NoticeTypeId.ACCOUNT_INACTIVE
        )
        is_warned = warned_at is not None and warned_at > user.last_active_at
        if is_warned and now - warned_at >= timedelta(days=warning_days):
            await _erase_logging_refusal(database, user.id, bcc_clients)


async def get_pseudonym(database: Database, subject_id: Id) -> str:
    """Gets the pseudonym of a user or project, giving it one if it has none

    Args:
        database: the database the pseudonyms are kept in
        subject_id: the id of the user or project

    Returns:
        the pseudonym, the same on every call until it is deleted
    """
    try:
        record = await database.update_one(
            Pseudonym,
            {"subject_id": subject_id},
            {
                "$setOnInsert": {
                    "pseudonym": secrets.token_hex(PSEUDONYM_BYTES),
                    "created_at": get_utc_now(),
                }
            },
            should_upsert=True,
        )
    except DuplicateKeyError:
        # another call inserted it between this one's find and insert
        record = await database.get(Pseudonym, subject_id)
    return record.pseudonym


async def delete_pseudonyms(database: Database, subject_ids: Sequence[Id]) -> int:
    """Deletes the pseudonyms of the given users and projects

    Args:
        database: the database the pseudonyms are kept in
        subject_ids: the ids of the users and projects

    Returns:
        the number of pseudonyms deleted
    """
    return await database.delete_many(
        Pseudonym, {"subject_id": {"$in": list(subject_ids)}}
    )


async def _check_no_projects_administered(database: Database, user_id: Id) -> None:
    """Raises UserAdministersProjectsError if the user administers a shared project"""
    projects = await auth.find_shared_projects_of_admin(database, user_id)
    if projects:
        raise UserAdministersProjectsError([project.name for project in projects])


async def _erase_logging_refusal(
    database: Database, user_id: Id, bcc_clients: Sequence[BccClient]
) -> None:
    """Erases the user, logging rather than raising if they administer projects"""
    try:
        await erase_user(database, user_id, bcc_clients)
    except UserAdministersProjectsError as error:
        logger.warning(f"user {user_id} is not erased: {error}")


async def _erase_on_backends(
    database: Database, user_id: Id, bcc_clients: Sequence[BccClient]
) -> None:
    """Asks each backend still pending to erase the user, then records those left, and
    the erasure complete if none is

    Raises:
        NotFoundError: no erasure of the user was recorded
    """
    erasure = await database.get(Erasure, user_id)
    if erasure is None:
        raise NotFoundError(f"user '{user_id}' not found")

    clients = {client.name: client for client in bcc_clients}
    pending_backends = []
    for name in erasure.pending_backends:
        client = clients.get(name)
        if client is None or not await _is_erased_on_backend(client, user_id):
            pending_backends.append(name)

    completed_at = None if pending_backends else get_utc_now()
    await database.update_one(
        Erasure,
        {"user_id": user_id},
        {"$set": {"pending_backends": pending_backends, "completed_at": completed_at}},
    )


async def _is_erased_on_backend(client: BccClient, user_id: Id) -> bool:
    """Asks the backend to erase the user, telling whether it has, or never knew them"""
    try:
        await client.delete_user(user_id, user_id=user_id, is_admin=True)
        return True
    except BccHttpError as error:
        if error.status_code == 404:
            return True
        logger.warning(
            f"backend {client.name} refused to erase user {user_id}: {error}"
        )
        return False
    except ServiceUnavailableError:
        logger.warning(f"backend {client.name} is unreachable to erase user {user_id}")
        return False
