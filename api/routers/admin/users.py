# This code is part of Tergite
#
# (C) Chalmers Next Labs AB 2026
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

from typing import List, Optional

from fastapi import APIRouter, Query, status

from api.dependencies import BccClientsDep, CurrentSuperuserDep, DatabaseDep
from services import privacy
from services.auth import UserRead
from services.auth import service as auth_service

router = APIRouter()


@router.get("/", tags=["users"])
async def find_users(
    database: DatabaseDep,
    requester: CurrentSuperuserDep,
    search: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
) -> List[UserRead]:
    """Finds users by part of their email, for an admin to see when each was last active
    and to erase one

    Args:
        database: the database where the users are stored
        requester: the superuser making the request; anyone else gets a 403
        search: a case-insensitive substring of the email; omit for the first page
        limit: the maximum number of users to return

    Returns:
        the matched users, alphabetically by email
    """
    users = await auth_service.find_users(database, search=search, limit=limit)
    return [UserRead.model_validate(user) for user in users]


@router.get("/emails/", tags=["users"])
async def get_user_emails(
    database: DatabaseDep,
    requester: CurrentSuperuserDep,
    search: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
) -> List[str]:
    """Gets user email addresses, for completing the admin project forms

    Superuser only, and deliberately so: a superuser already sees every member address
    through ProjectAdminView, whereas a directory of addresses handed to any logged-in
    user would be a disclosure. Returns addresses alone, never the user records.

    Args:
        database: the database where the users are stored
        requester: the superuser making the request; anyone else gets a 403
        search: a case-insensitive substring of the address; omit for the first page
        limit: the maximum number of addresses to return

    Returns:
        the matched email addresses, alphabetically
    """
    return await auth_service.get_user_emails(database, search=search, limit=limit)


@router.delete("/{user_id}", tags=["users"], status_code=status.HTTP_204_NO_CONTENT)
async def erase_user(
    database: DatabaseDep,
    bcc_clients: BccClientsDep,
    requester: CurrentSuperuserDep,
    user_id: str,
) -> None:
    """Erases the user from MSS and its backends

    Repeating it finishes an erasure that was cut short, or that a backend missed.

    Args:
        database: the database MSS keeps its data in
        bcc_clients: the clients of every backend
        requester: the superuser making the request; anyone else gets a 403
        user_id: the id of the user

    Raises:
        NotFoundError (404): there is no such user
        UserAdministersProjectsError (409): the user administers projects other than
            their personal one
    """
    await privacy.erase_user(database, user_id, bcc_clients)
