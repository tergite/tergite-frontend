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

"""The retention tasks, on each database: finishing erasures, and warning then erasing
inactive users"""

from datetime import timedelta

import pytest

from libs.storage import Database
from services import notices
from services.auth import User, ensure_roles
from services.notices import Notice, NoticeTypeId
from services.privacy import (
    Erasure,
    erase_inactive_users,
    finish_erasures,
    warn_inactive_users,
)
from services.schemas import SCHEMAS
from tests._utils.bcc import FakeBccClient
from utils.config import NoticesConfig
from utils.date_time import datetime_to_zulu, get_utc_now
from utils.exc import ServiceUnavailableError

_INACTIVE_DAYS = 100
_WARNING_DAYS = 10


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    await ensure_roles(database)
    await notices.on_startup(database, conf=NoticesConfig(), is_email_enabled=False)
    yield database
    await database.close()


async def test_an_erasure_cut_short_is_finished(database):
    user = await database.insert(User, User(email="ann.doe@example.com"))
    await database.insert(Erasure, Erasure(user_id=user.id))

    await finish_erasures(database, [])

    assert await database.get(User, user.id) is None
    assert (await database.get(Erasure, user.id)).completed_at is not None


async def test_a_backend_missed_is_told_when_erasures_are_finished(database):
    pingu = FakeBccClient("Pingu", error=ServiceUnavailableError("down"))
    erasure = Erasure(user_id="0" * 24, pending_backends=["Pingu"])
    await database.insert(Erasure, erasure)

    await finish_erasures(database, [pingu])
    pingu.error = None
    await finish_erasures(database, [pingu])

    assert len(pingu.deleted_user_ids) == 2
    assert (await database.get(Erasure, erasure.user_id)).completed_at is not None


@pytest.mark.parametrize("inactive_days, is_warned", [(85, False), (95, True)])
async def test_a_user_is_warned_ahead_of_their_erasure(
    database, inactive_days, is_warned
):
    user = await _insert_user(database, inactive_days=inactive_days)

    await warn_inactive_users(database, _INACTIVE_DAYS, _WARNING_DAYS)

    warnings = await database.find(Notice, {"user_id": user.id})
    assert len(warnings) == int(is_warned)
    if is_warned:
        assert warnings[0].type == NoticeTypeId.ACCOUNT_INACTIVE


async def test_a_user_is_warned_once(database):
    user = await _insert_user(database, inactive_days=95)

    await warn_inactive_users(database, _INACTIVE_DAYS, _WARNING_DAYS)
    await warn_inactive_users(database, _INACTIVE_DAYS, _WARNING_DAYS)

    assert await database.count(Notice, {"user_id": user.id}) == 1


async def test_a_user_active_since_their_warning_is_warned_again(database):
    user = await _insert_user(database, inactive_days=95)
    await _insert_warning(database, user, days_ago=200)

    await warn_inactive_users(database, _INACTIVE_DAYS, _WARNING_DAYS)

    assert await database.count(Notice, {"user_id": user.id}) == 2


@pytest.mark.parametrize(
    "warned_days_ago, is_erased", [(None, False), (5, False), (11, True)]
)
async def test_an_inactive_user_is_erased_only_once_warned_long_enough(
    database, warned_days_ago, is_erased
):
    user = await _insert_user(database, inactive_days=120)
    if warned_days_ago is not None:
        await _insert_warning(database, user, days_ago=warned_days_ago)

    await erase_inactive_users(database, _INACTIVE_DAYS, _WARNING_DAYS, [])

    assert (await database.get(User, user.id) is None) is is_erased


async def test_an_active_user_is_not_erased(database):
    user = await _insert_user(database, inactive_days=5)
    await _insert_warning(database, user, days_ago=50)

    await erase_inactive_users(database, _INACTIVE_DAYS, _WARNING_DAYS, [])

    assert await database.get(User, user.id) is not None


async def _insert_user(database: Database, inactive_days: int) -> User:
    """A user last active the given days ago"""
    last_active_at = get_utc_now() - timedelta(days=inactive_days)
    return await database.insert(
        User, User(email="ann.doe@example.com", last_active_at=last_active_at)
    )


async def _insert_warning(database: Database, user: User, days_ago: int) -> None:
    """A warning to the user, sent the given days ago"""
    sent_at = datetime_to_zulu(get_utc_now() - timedelta(days=days_ago))
    await database.insert(
        Notice,
        Notice(
            type=NoticeTypeId.ACCOUNT_INACTIVE,
            title="t",
            body="b",
            user_id=user.id,
            created_at=sent_at,
        ),
    )
