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

"""Router for my account as a whole: downloading its data, and erasing it"""

from fastapi import APIRouter, Response, status

from api.auth import AUTH
from api.dependencies import BccClientsDep, CurrentUserDep, DatabaseDep
from libs.authlib import clear_session_cookie
from services import privacy
from services.privacy import ErasureConfirmation, UserData
from utils.exc import InvalidInputError

router = APIRouter()


@router.get("/data", response_model=UserData)
async def get_my_data(database: DatabaseDep, user: CurrentUserDep) -> UserData:
    """Gets everything MSS holds about the current user, for them to download

    Args:
        database: the database MSS keeps its data in
        user: the current user

    Returns:
        their profile, projects, app tokens, jobs, requests, notices and preferences
    """
    return await privacy.get_user_data(database, user)


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
async def erase_me(
    database: DatabaseDep,
    bcc_clients: BccClientsDep,
    user: CurrentUserDep,
    confirmation: ErasureConfirmation,
) -> Response:
    """Erases the current user from MSS and its backends, and signs them out

    Args:
        database: the database MSS keeps its data in
        bcc_clients: the clients of every backend
        user: the current user
        confirmation: the user's own email, to show they mean it

    Raises:
        InvalidInputError (400): the email is not the user's
        UserAdministersProjectsError (409): the user administers projects other than
            their personal one
    """
    if confirmation.email.lower() != user.email.lower():
        raise InvalidInputError("the email is not yours")

    await privacy.erase_user(database, str(user.id), bcc_clients)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response, AUTH.cookie)
    return response
