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
from typing import List, Optional

from libs.storage import Database
from utils.config import AuthConfig, UserRole

from . import providers
from .app_tokens import service as app_tokens
from .projects import service as projects
from .users.dtos import Role, User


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
    user_filter = {}
    if search:
        user_filter["email"] = {"$regex": re.escape(search), "$options": "i"}

    users = await database.find(User, filter=user_filter, sort=["email"], limit=limit)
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
