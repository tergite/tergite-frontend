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
from typing import Sequence

from libs.storage import Database, DuplicateKeyError, Id
from services import auth, jobs, notices, requests
from utils.date_time import get_utc_now
from utils.exc import NotFoundError

from .dtos import Erasure, Pseudonym
from .exc import UserAdministersProjectsError

PSEUDONYM_BYTES = 16


async def erase_user(database: Database, user_id: Id) -> None:
    """Erases the user from MSS: everything docs/privacy.md lists for them is deleted,
    or stripped of them where another user or project still needs the record

    An erasure is recorded before it starts, so repeating it finishes one cut short.

    Args:
        database: the database MSS keeps its data in
        user_id: the id of the user

    Raises:
        NotFoundError: there is no such user, and none was being erased
        UserAdministersProjectsError: the user administers projects other than their
            personal one, which must be transferred first
    """
    user = await auth.get_user(database, user_id)
    if user is None:
        await _complete_erasure(database, user_id)
        return

    await _check_no_projects_administered(database, user_id)
    await database.update_one(
        Erasure,
        {"user_id": user_id},
        {"$setOnInsert": {"requested_at": get_utc_now()}},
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
    await _complete_erasure(database, user_id)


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


async def _complete_erasure(database: Database, user_id: Id) -> None:
    """Marks the user's erasure complete, raising NotFoundError if none was recorded"""
    erasure = await database.update_one(
        Erasure, {"user_id": user_id}, {"$set": {"completed_at": get_utc_now()}}
    )
    if erasure is None:
        raise NotFoundError(f"user '{user_id}' not found")
