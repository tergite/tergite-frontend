# This code is part of Tergite
#
# (C) Copyright Chalmers Next Labs 2024, 2026
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

import pytest

from services.auth import User
from tests._utils.auth import (
    TEST_SUPERUSER_DICT,
    TEST_SYSTEM_USER_DICT,
    TEST_USER_DICT,
    TEST_USER_ID,
    get_auth_cookie,
)
from utils.config import UserRole

_MY_USER_INFO_REQUESTS = [
    (user, get_auth_cookie(str(user["_id"])))
    for user in [TEST_USER_DICT, TEST_SUPERUSER_DICT, TEST_SYSTEM_USER_DICT]
]


@pytest.mark.parametrize("user, cookies", _MY_USER_INFO_REQUESTS)
def test_view_my_user_profile(user, cookies, client):
    """Any user can view only their own single user information at /me/profile"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get("/me/profile", cookies=cookies)

        raw_data = response.json()
        got = {**raw_data, "roles": sorted(raw_data.get("roles"))}
        expected = {
            "id": str(user["_id"]),
            "email": user["email"],
            "is_active": True,
            "is_verified": user["is_verified"],
            "is_superuser": UserRole.ADMIN in user["roles"],
            "roles": sorted(user.get("roles")),
            "last_active_at": None,
            "is_excluded_from_statistics": False,
        }

        assert response.status_code == 200
        assert got == expected


def test_i_can_exclude_myself_from_statistics(client, user_jwt_cookie, db):
    with client as client:
        response = client.patch(
            "/me/profile",
            cookies=user_jwt_cookie,
            json={"is_excluded_from_statistics": True},
        )

    assert response.status_code == 200
    assert response.json()["is_excluded_from_statistics"] is True
    assert db.get(User, TEST_USER_ID).is_excluded_from_statistics is True


def test_i_cannot_change_my_roles_through_my_profile(client, user_jwt_cookie, db):
    with client as client:
        client.patch(
            "/me/profile",
            cookies=user_jwt_cookie,
            json={"is_excluded_from_statistics": False, "roles": ["admin"]},
        )

    assert db.get(User, TEST_USER_ID).roles == {UserRole.USER}
