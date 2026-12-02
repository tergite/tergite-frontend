# This code is part of Tergite
#
# (C) Copyright Chalmers Next Labs 2024
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.
"""Integration tests for the auth router"""

import re
from typing import List, Optional

import httpx
import pytest
from pytest_lazyfixture import lazy_fixture

import settings
from libs.storage import Database, derive_id
from services.auth import Project, User
from tests._utils.auth import (
    TEST_GITHUB_PROFILE,
    TEST_SUPERUSER_EMAIL,
    TEST_USER_EMAIL,
    TEST_USER_ID,
    is_valid_jwt,
)
from tests._utils.oauth import TEST_NEXT_COOKIE_URL
from tests._utils.records import (
    copy_records,
    filter_by_equality,
    order_by_many,
    pop_field,
)
from tests._utils.storage import insert_if_not_exist

_USER_EMAIL_COOKIES_FIXTURE = [
    (TEST_USER_EMAIL, lazy_fixture("user_jwt_cookie")),
    (TEST_SUPERUSER_EMAIL, lazy_fixture("admin_jwt_cookie")),
]

_AUTH_PROVIDERS = [
    dict(
        name="chalmers",
        url="http://testserver/auth/chalmers/auto-authorize",
        email_domain="chalmers.com",
    ),
    dict(
        name="github",
        url="http://testserver/auth/github/auto-authorize",
        email_domain="example.com",
    ),
    dict(
        name="gitlab",
        url="http://testserver/auth/gitlab/auto-authorize",
        email_domain="example.com",
    ),
]

_SKIP_LIMIT_SORT_PARAMS = [
    (0, 1, ["-name", "email_domain"]),
    (1, 4, None),
    (1, 3, ["name"]),
    (None, 10, None),
    (0, None, ["url"]),
]
_SEARCH_PARAMS = [
    {"email_domain": "example.com"},
    {"email_domain": "example.com", "name": "github"},
    {"email_domain": "example.com", "name": "gitlab"},
    {"email_domain": "chalmers.com"},
    {},
]
# paging and searching are independent, so each is tested without the other
_PAGINATE_AND_SEARCH_PARAMS = [
    *((skip, limit, sort, {}) for skip, limit, sort in _SKIP_LIMIT_SORT_PARAMS),
    *((None, None, None, search) for search in _SEARCH_PARAMS if search),
]


_AUTH_COOKIE_REGEX = re.compile(
    r"some-cookie=(.*); Domain=testserver; HttpOnly; Max-Age=3600; Path=/; SameSite=lax; Secure"
)
_STALE_AUTH_COOKIE_REGEX = re.compile(
    r'some-cookie=""; Domain=testserver; HttpOnly; Max-Age=0; Path=/; SameSite=lax; Secure'
)


def test_no_auth_health(client):
    """GET '/health' can be accessed without authentication"""
    with client as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_github_cookie_authorize(client):
    """github users can authorize at /auth/github/authorize using cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(f"/auth/github/authorize?next={TEST_NEXT_COOKIE_URL}")
        auth_url_pattern = r"^https\:\/\/github\.com\/login\/oauth\/authorize\?response_type\=code\&client_id\=test-tergite-client-id\&redirect_uri\=http\%3A\%2F\%2Ftestserver\%2Fauth\%2Fgithub\%2Fcallback\&state=.*&scope=user\+user\%3Aemail$"

        got = response.json()
        assert response.status_code == 200
        assert re.match(auth_url_pattern, got["authorization_url"]) is not None


def test_github_cookie_auto_authorize(client):
    """github users can automatically be redirected to auth url at /auth/github/auto-authorize using cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(
            f"/auth/github/auto-authorize?next={TEST_NEXT_COOKIE_URL}",
            follow_redirects=False,
        )
        auth_url_pattern = r"^https\:\/\/github\.com\/login\/oauth\/authorize\?response_type\=code\&client_id\=test-tergite-client-id\&redirect_uri\=http\%3A\%2F\%2Ftestserver\%2Fauth\%2Fgithub\%2Fcallback\&state=.*&scope=user\+user\%3Aemail$"

        got = response.headers["location"]
        assert response.status_code == 307
        assert re.match(auth_url_pattern, got) is not None


def test_chalmers_cookie_authorize(client):
    """Chalmers' users can authorize at /auth/chalmers/authorize using cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(f"/auth/chalmers/authorize?next={TEST_NEXT_COOKIE_URL}")
        auth_url_pattern = r"^https\:\/\/login\.microsoftonline\.com\/common\/oauth2\/v.*\/authorize\?response_type\=code\&client_id\=test-chalmers-client-id\&redirect_uri\=http\%3A\%2F\%2Ftestserver\%2Fauth\%2Fchalmers\%2Fcallback\&state=.*\&scope\=User\.Read\&response_mode\=query$"

        got = response.json()
        assert response.status_code == 200
        assert re.match(auth_url_pattern, got["authorization_url"]) is not None


def test_chalmers_cookie_auto_authorize(client):
    """Chalmers' users can be automatically redirected at /auth/chalmers/auto-authorize using cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(
            f"/auth/chalmers/auto-authorize?next={TEST_NEXT_COOKIE_URL}",
            follow_redirects=False,
        )
        auth_url_pattern = r"^https\:\/\/login\.microsoftonline\.com\/common\/oauth2\/v.*\/authorize\?response_type\=code\&client_id\=test-chalmers-client-id\&redirect_uri\=http\%3A\%2F\%2Ftestserver\%2Fauth\%2Fchalmers\%2Fcallback\&state=.*\&scope\=User\.Read\&response_mode\=query$"

        got = response.headers["location"]
        assert response.status_code == 307
        assert re.match(auth_url_pattern, got) is not None


def test_github_cookie_callback(client, github_user, cookie_oauth_state):
    """Github users can be redirected to /auth/github/callback to get their JWT cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(
            f"/auth/github/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

        assert response.headers["location"] == TEST_NEXT_COOKIE_URL
        assert response.status_code == 307
        access_token = _get_token_from_cookie(response)
        assert is_valid_jwt(access_token)


def test_github_cookie_callback_disallowed_email(
    client, invalid_github_user, cookie_oauth_state
):
    """Forbidden error raised when user email returned does not match Github user email regex even with cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(
            f"/auth/github/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

        got = response.json()
        assert response.status_code == 403
        assert got == {"detail": "user not permitted"}


def test_chalmers_cookie_callback(client, chalmers_user, cookie_oauth_state):
    """Chalmers' users can be redirected to /auth/chalmers/callback to get their cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(
            f"/auth/chalmers/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

        assert response.headers["location"] == TEST_NEXT_COOKIE_URL
        assert response.status_code == 307
        access_token = _get_token_from_cookie(response)
        assert is_valid_jwt(access_token)


def test_chalmers_cookie_callback_disallowed_email(
    client, invalid_chalmers_user, cookie_oauth_state
):
    """Forbidden error raised when user email returned does not match Chalmers email regex even with cookies"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(
            f"/auth/chalmers/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

        got = response.json()
        assert response.status_code == 403
        assert got == {"detail": "user not permitted"}


def test_already_existing_user_github(client, github_user, db, cookie_oauth_state):
    """GitHub users who already exist under other providers raise OAUTH_USER_ALREADY_EXISTS error"""
    # using context manager to ensure on_startup runs
    with client as client:
        insert_if_not_exist(db, User, {"email": TEST_GITHUB_PROFILE["email"]})

        github_resp = client.get(
            f"/auth/github/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

        got = github_resp.json()
        assert github_resp.status_code == 400
        assert got == {"detail": "OAUTH_USER_ALREADY_EXISTS"}


def test_already_existing_user_chalmers(
    client, chalmers_user, cookie_oauth_state, insert_chalmers_user
):
    """Chalmers' users who already exist under other providers can be associated with old records"""
    # using context manager to ensure on_startup runs
    with client as client:
        chalmers_resp = client.get(
            f"/auth/chalmers/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

        assert chalmers_resp.headers["location"] == TEST_NEXT_COOKIE_URL
        assert chalmers_resp.status_code == 307
        access_token = _get_token_from_cookie(chalmers_resp)
        assert is_valid_jwt(access_token)


def test_login(client):
    """POST to /auth/login returns 404"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.post("/auth/login", json={})

        got = response.json()
        assert response.status_code == 404
        assert got == {"detail": "Not Found"}


@pytest.mark.parametrize("user_email, cookies", _USER_EMAIL_COOKIES_FIXTURE)
def test_logout(
    user_email, cookies, client, inserted_projects, inserted_app_tokens, freezer
):
    """POST /auth/logout/ logs out current user"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.post("/auth/logout", cookies=cookies)
        set_cookie_header = response.headers["set-cookie"]
        assert _STALE_AUTH_COOKIE_REGEX.match(set_cookie_header) is not None
        assert response.json() == {"message": "logged out"}


@pytest.mark.parametrize("skip, limit, sort, search", _PAGINATE_AND_SEARCH_PARAMS)
def test_find_auth_providers(
    client,
    skip: Optional[int],
    limit: Optional[int],
    sort: Optional[List[str]],
    search: dict,
):
    """Get to /auth/providers/?email_domain=...&name=... can search for the providers that fulfill the given filters"""
    query_string = "?"
    slice_end = len(_AUTH_PROVIDERS)
    slice_start = 0
    sort_fields = [
        "name",
    ]
    if limit is not None:
        query_string += f"limit={limit}&"
        slice_end = limit
    if skip is not None:
        query_string += f"skip={skip}&"
        slice_start = skip
        slice_end += skip
    if sort is not None:
        sort_fields = sort
        for sort_field in sort_fields:
            query_string += f"sort={sort_field}&"

    # Adding search
    for key, value in search.items():
        query_string += f"{key}={value}&"

    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get(f"/auth/providers/{query_string}")
        got = response.json()

        filtered_data = filter_by_equality(
            copy_records(_AUTH_PROVIDERS), filters=search
        )
        sorted_data = order_by_many(filtered_data, fields=sort_fields)
        pop_field(sorted_data, field="email_domain")
        expected = {
            "skip": slice_start,
            "limit": limit,
            "data": sorted_data[slice_start:slice_end],
        }

        assert response.status_code == 200
        assert got == expected


@pytest.mark.parametrize("email_domain", ["blablah.foo"])
def test_get_auth_providers_unsupported_domains(client, email_domain):
    """GET /auth/providers returns 404 for unsupported email domain"""
    # using context manager to ensure on_startup runs
    with client as client:
        response = client.get("/auth/providers/", params={"email_domain": email_domain})
        got = response.json()
        assert got == {"detail": "Not Found"}
        assert response.status_code == 404


def test_login_creates_personal_project(client, github_user, cookie_oauth_state, db):
    """A user gets their personal project, with the configured allowance, on first login"""
    with client as client:
        response = client.get(
            f"/auth/github/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )
        user = db.find_one(User, {"email": TEST_GITHUB_PROFILE["email"]})
        project = _get_personal_project(db, user.id)

        assert response.status_code == 307
        assert project.name == "paul.doe (personal)"
        assert project.is_personal is True
        assert project.qpu_seconds == settings.CONFIG.projects.personal_qpu_seconds
        assert project.admin_id == user.id
        assert project.user_ids == [user.id]


def test_second_login_does_not_duplicate_personal_project(
    client, github_user, cookie_oauth_state, db
):
    """Creating the personal project on login is idempotent"""
    url = f"/auth/github/callback?code=test&state={cookie_oauth_state}"

    with client as client:
        client.get(url, follow_redirects=False)
        client.get(url, follow_redirects=False)
        user = db.find_one(User, {"email": TEST_GITHUB_PROFILE["email"]})

        assert db.count(Project, {"admin_id": user.id, "is_personal": True}) == 1


def test_existing_user_gets_personal_project_on_login(
    client, chalmers_user, cookie_oauth_state, db, insert_chalmers_user
):
    """A user predating personal projects gets theirs on next login, with no migration"""
    with client as client:
        project_before = _get_personal_project(db, insert_chalmers_user.id)
        response = client.get(
            f"/auth/chalmers/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

        assert project_before is None
        assert response.status_code == 307
        assert _get_personal_project(db, insert_chalmers_user.id) is not None


def test_concurrent_logins_yield_one_personal_project(
    client, github_user, cookie_oauth_state, db, mocker
):
    """A login losing the race to create the personal project re-reads the winner's

    Simulated by making the existence check miss once, so the insert hits the unique
    index on _id exactly as the loser of a real race would.
    """
    url = f"/auth/github/callback?code=test&state={cookie_oauth_state}"
    real_get = Database.get
    calls = []

    async def miss_once(self, schema, key):
        if schema is not Project:
            return await real_get(self, schema, key)
        calls.append(key)
        return None if len(calls) == 1 else await real_get(self, schema, key)

    with client as client:
        client.get(url, follow_redirects=False)
        mocker.patch.object(Database, "get", miss_once)
        response = client.get(url, follow_redirects=False)
        user = db.find_one(User, {"email": TEST_GITHUB_PROFILE["email"]})

        assert response.status_code == 307
        assert len(calls) == 2
        assert db.count(Project, {"admin_id": user.id, "is_personal": True}) == 1


def _get_token_from_cookie(resp: httpx.Response) -> Optional[str]:
    """Extracts the access token from the cookie"""
    return _AUTH_COOKIE_REGEX.match(resp.headers["set-cookie"]).group(1)


def _get_personal_project(db, user_id: str) -> Optional[Project]:
    """Gets the personal project of the given user from the database

    Args:
        db: the database where the projects are stored
        user_id: the id of the user

    Returns:
        the personal project or None if the user has none
    """
    return db.get(Project, derive_id(user_id, namespace="project"))


def test_signing_in_marks_the_user_active(client, github_user, cookie_oauth_state, db):
    with client as client:
        client.get(
            f"/auth/github/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

    user = db.find_one(User, {"email": TEST_GITHUB_PROFILE["email"]})
    assert user.last_active_at is not None


def test_using_an_app_token_marks_its_user_active(client, app_token_header, db):
    with client as client:
        client.get("/jobs/", headers=app_token_header)

    user = db.get(User, TEST_USER_ID)
    assert user.last_active_at is not None
