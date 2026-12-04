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

"""MSS's log names no user by email or username, as docs/privacy.md says"""

from typing import Any, Generator, List

import pytest
from loguru import logger

from tests._utils.auth import (
    TEST_GITHUB_PROFILE,
    TEST_OUTSIDER_EMAIL,
    TEST_PROJECT_ID,
    TEST_USER_EMAIL,
)


@pytest.fixture
def log_messages() -> Generator[List[str], Any, None]:
    """Every message MSS logs during the test, at any level"""
    messages: List[str] = []
    sink_id = logger.add(messages.append, level="DEBUG")
    yield messages
    logger.remove(sink_id)


def test_signing_in_logs_no_email_or_username(
    client, github_user, cookie_oauth_state, log_messages
):
    email = TEST_GITHUB_PROFILE["email"]

    with client as client:
        client.get(
            f"/auth/github/callback?code=test&state={cookie_oauth_state}",
            follow_redirects=False,
        )

    log_text = "".join(log_messages)
    assert email not in log_text
    assert email.split("@")[0] not in log_text


def test_deciding_a_request_logs_no_email_or_username(
    client, outsider_jwt_cookie, user_jwt_cookie, log_messages
):
    access_request = {
        "type": "project-access",
        "resource_id": TEST_PROJECT_ID,
        "reason": "let me in",
    }

    with client as client:
        request_id = client.post(
            "/me/requests/", cookies=outsider_jwt_cookie, json=access_request
        ).json()["id"]
        client.put(
            f"/me/requests/{request_id}",
            cookies=user_jwt_cookie,
            json={"status": "approved"},
        )

    log_text = "".join(log_messages)
    for email in (TEST_OUTSIDER_EMAIL, TEST_USER_EMAIL):
        assert email not in log_text
        assert email.split("@")[0] not in log_text
