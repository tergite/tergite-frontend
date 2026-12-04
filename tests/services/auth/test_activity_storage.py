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

"""Marking users active, on each database: at most once a day"""

from datetime import timedelta

import pytest

from libs.storage import Database
from services import auth
from services.auth import User, ensure_roles, mark_active
from utils.date_time import get_utc_now

# MongoDB keeps milliseconds
_MILLISECOND = timedelta(milliseconds=1)


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=auth.SCHEMAS)
    await database.setup()
    await ensure_roles(database)
    yield database
    await database.close()


async def test_a_user_never_active_is_marked_active_now(database):
    user = await database.insert(User, User(email="ann.doe@example.com"))
    before = get_utc_now()

    await mark_active(database, user)

    marked = await database.get(User, user.id)
    assert marked.last_active_at >= before - _MILLISECOND


@pytest.mark.parametrize("hours_ago, is_marked", [(2, False), (25, True)])
async def test_a_user_is_marked_active_at_most_once_a_day(
    database, hours_ago, is_marked
):
    last_active_at = get_utc_now() - timedelta(hours=hours_ago)
    user = await database.insert(
        User, User(email="ann.doe@example.com", last_active_at=last_active_at)
    )

    await mark_active(database, user)

    marked = await database.get(User, user.id)
    assert (marked.last_active_at - last_active_at > _MILLISECOND) is is_marked
