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

"""Integration tests for downloading and erasing my account, at /me/data and /me/"""

import httpx
import pytest

from services.auth import AppToken, Project, User
from services.privacy import Erasure
from tests._utils.auth import (
    TEST_APP_TOKEN_STRING,
    TEST_OUTSIDER_EMAIL,
    TEST_PROJECT_ID,
    TEST_PROJECT_NAME,
    TEST_SYSTEM_USER_EMAIL,
    TEST_SYSTEM_USER_ID,
    TEST_USER_EMAIL,
    TEST_USER_ID,
    get_auth_cookie,
)


@pytest.fixture
def system_user_jwt_cookie():
    """The auth cookie of a member, not the admin, of the test project"""
    yield get_auth_cookie(TEST_SYSTEM_USER_ID)


@pytest.fixture
def mock_bcc_erasures(respx_mock):
    """Backends that erase any user they are asked to"""
    route = respx_mock.delete(url__regex=r"http://testclient/users/\w+").mock(
        return_value=httpx.Response(200, json={"status": "success"})
    )
    yield route


def test_my_data_holds_what_mss_keeps_about_me(client, user_jwt_cookie):
    with client as client:
        response = client.get("/me/data", cookies=user_jwt_cookie)

    got = response.json()
    assert response.status_code == 200
    assert got["profile"]["email"] == TEST_USER_EMAIL
    assert TEST_PROJECT_ID in [project["id"] for project in got["projects"]]
    assert got["app_tokens"]
    assert set(got) == {
        "profile",
        "oauth_accounts",
        "projects",
        "app_tokens",
        "jobs",
        "requests",
        "notices",
        "email_preferences",
    }


def test_my_data_holds_no_secrets(client, user_jwt_cookie):
    with client as client:
        response = client.get("/me/data", cookies=user_jwt_cookie)

    assert TEST_APP_TOKEN_STRING not in response.text
    assert "hashed_password" not in response.text
    assert "access_token" not in response.text


def test_my_data_holds_no_one_elses(client, outsider_jwt_cookie):
    with client as client:
        response = client.get("/me/data", cookies=outsider_jwt_cookie)

    got = response.json()
    assert got["profile"]["email"] == TEST_OUTSIDER_EMAIL
    assert got["projects"] == []
    assert got["app_tokens"] == []
    assert TEST_USER_EMAIL not in response.text


def test_erasing_me_deletes_me_and_signs_me_out(
    client, system_user_jwt_cookie, db, mock_bcc_erasures
):
    with client as client:
        response = client.request(
            "DELETE",
            "/me/",
            cookies=system_user_jwt_cookie,
            json={"email": TEST_SYSTEM_USER_EMAIL.upper()},
        )
        profile_response = client.get("/me/profile", cookies=system_user_jwt_cookie)

    project = db.get(Project, TEST_PROJECT_ID)
    assert response.status_code == 204
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert profile_response.status_code == 401
    assert db.get(User, TEST_SYSTEM_USER_ID) is None
    assert db.find(AppToken, {"user_id": TEST_SYSTEM_USER_ID}) == []
    assert TEST_SYSTEM_USER_ID not in project.user_ids
    assert db.get(Erasure, TEST_SYSTEM_USER_ID).completed_at is not None
    assert mock_bcc_erasures.call_count > 0


def test_erasing_me_needs_my_own_email(client, system_user_jwt_cookie, db):
    with client as client:
        response = client.request(
            "DELETE",
            "/me/",
            cookies=system_user_jwt_cookie,
            json={"email": TEST_USER_EMAIL},
        )

    assert response.status_code == 400
    assert db.get(User, TEST_SYSTEM_USER_ID) is not None


def test_an_admin_of_a_shared_project_is_told_to_transfer_it(
    client, user_jwt_cookie, db
):
    with client as client:
        response = client.request(
            "DELETE", "/me/", cookies=user_jwt_cookie, json={"email": TEST_USER_EMAIL}
        )

    assert response.status_code == 409
    assert TEST_PROJECT_NAME in response.json()["detail"]
    assert db.get(User, TEST_USER_ID) is not None
