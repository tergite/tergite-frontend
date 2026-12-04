# This code is part of Tergite
#
# (C) Copyright Martin Ahindura 2023
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

"""The auth service's startup, what it tells about users, and erasing one"""

import re
from datetime import datetime, timedelta
from typing import List, Optional, Sequence, Set

from libs.storage import Database
from utils.config import AuthConfig, UserRole
from utils.date_time import datetime_to_zulu, get_utc_now

from . import providers
from .app_tokens import service as app_tokens
from .projects import service as projects
from .projects.dtos import DeletedProject
from .users.dtos import Role, User, UserUpdate

# a user is marked active at most once in this long, so using a token writes rarely
ACTIVITY_PRECISION = timedelta(days=1)


async def on_startup(database: Database, conf: AuthConfig) -> None:
    """Runs init operations when the application is starting up

    Args:
        database: the database where the users and their roles are kept
        conf: the auth configuration, whose clients are the auth providers listed
    """
    providers.set_auth_providers(conf.clients)
    await ensure_roles(database)


async def ensure_roles(database: Database) -> None:
    """Stores every role users may hold, so that their roles can reference it

    Args:
        database: the database where the roles are kept
    """
    for role in UserRole:
        await database.update_one(
            Role, {"name": role}, {"$set": {"name": role}}, should_upsert=True
        )


async def on_sign_in(database: Database, user: User, qpu_seconds: float) -> None:
    """Readies a user who has just signed in: marks them active and makes sure they
    have their personal project

    Args:
        database: the database where the users and projects are kept
        user: the user who signed in
        qpu_seconds: the QPU seconds a new personal project starts with
    """
    await mark_active(database, user)
    await projects.ensure_personal_project(database, user, qpu_seconds)


async def mark_active(database: Database, user: User) -> None:
    """Records that the user is active now, unless it was recorded within the last day

    Args:
        database: the database where the users are kept
        user: the user who signed in or used an app token
    """
    now = get_utc_now()
    if (
        user.last_active_at is not None
        and now - user.last_active_at < ACTIVITY_PRECISION
    ):
        return
    await database.update_one(User, {"id": user.id}, {"$set": {"last_active_at": now}})


async def update_user(database: Database, user_id: str, changes: UserUpdate) -> User:
    """Changes what a user may change in their own profile

    Args:
        database: the database where the users are kept
        user_id: the id of the user
        changes: the new values

    Returns:
        the user, changed
    """
    return await database.update_one(
        User, {"id": user_id}, {"$set": changes.model_dump()}
    )


async def find_excluded_user_ids(
    database: Database, user_ids: Sequence[str]
) -> Set[str]:
    """Finds which of the users excluded themselves from statistics

    Args:
        database: the database where the users are kept
        user_ids: the ids of the users

    Returns:
        the ids of those excluded
    """
    users = await database.find(
        User, {"id": {"$in": list(user_ids)}, "is_excluded_from_statistics": True}
    )
    return {user.id for user in users}


async def find_inactive_users(database: Database, before: datetime) -> List[User]:
    """Finds the users last active before the given time; those never marked are left out

    Args:
        database: the database where the users are kept
        before: the time they have been inactive since

    Returns:
        the users, longest inactive first
    """
    return await database.find(
        User, {"last_active_at": {"$lt": before}}, sort=["last_active_at"]
    )


async def delete_deleted_projects_before(database: Database, before: datetime) -> int:
    """Deletes the records of the projects deleted before the given time

    Args:
        database: the database where the deleted projects are kept
        before: the time before which they were deleted

    Returns:
        the number of records deleted
    """
    return await database.delete_many(
        DeletedProject, {"created_at": {"$lt": datetime_to_zulu(before)}}
    )


async def find_users(
    database: Database, search: Optional[str] = None, limit: int = 20
) -> List[User]:
    """Finds users by part of their email, alphabetically

    Args:
        database: the database where the users are kept
        search: a case-insensitive substring of the email; omit for the first page
        limit: the most users to return

    Returns:
        the users
    """
    user_filter = {}
    if search:
        user_filter["email"] = {"$regex": re.escape(search), "$options": "i"}
    return await database.find(User, filter=user_filter, sort=["email"], limit=limit)


async def get_user_emails(
    database: Database, search: Optional[str] = None, limit: int = 20
) -> List[str]:
    """Gets user email addresses, alphabetically

    Returns addresses alone, never the user records: the callers that may see this
    are completing a form, not reading a directory.

    Args:
        database: the database where the users are kept
        search: a case-insensitive substring of the address; omit for the first page
        limit: the maximum number of addresses to return

    Returns:
        the matched email addresses
    """
    users = await find_users(database, search=search, limit=limit)
    return [user.email for user in users]


async def get_user(database: Database, user_id: str) -> Optional[User]:
    """Gets the user of the given id

    Args:
        database: the database where the users are kept
        user_id: the id of the user

    Returns:
        the user, or None if there is none
    """
    return await database.get(User, user_id)


async def erase_user(database: Database, user_id: str) -> None:
    """Erases the user, their app tokens and their personal project, and removes them
    from every other project

    Safe to repeat. The user must administer no project but their personal one.

    Args:
        database: the database where the users, projects and app tokens are kept
        user_id: the id of the user
    """
    await app_tokens.delete_user_tokens(database, user_id)
    await projects.erase_member(database, user_id)
    await database.delete_many(User, {"id": user_id})
