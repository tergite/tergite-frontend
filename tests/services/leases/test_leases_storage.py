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

"""Leases, on each database: one holder at a time, until it expires or is released"""

import pytest

from libs.storage import Database
from services.leases import SCHEMAS, release_lease, take_lease


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    yield database
    await database.close()


async def test_a_lease_has_one_holder_at_a_time(database):
    assert await take_lease(database, "worker", "a", ttl_seconds=60) is True
    assert await take_lease(database, "worker", "b", ttl_seconds=60) is False
    assert await take_lease(database, "worker", "a", ttl_seconds=60) is True


async def test_an_expired_lease_is_taken_over(database):
    await take_lease(database, "worker", "a", ttl_seconds=-1)

    assert await take_lease(database, "worker", "b", ttl_seconds=60) is True
    assert await take_lease(database, "worker", "a", ttl_seconds=60) is False


async def test_a_released_lease_is_taken_over_at_once(database):
    await take_lease(database, "worker", "a", ttl_seconds=60)

    await release_lease(database, "worker", "b")
    is_taken_before_release = await take_lease(database, "worker", "b", ttl_seconds=60)
    await release_lease(database, "worker", "a")

    assert is_taken_before_release is False
    assert await take_lease(database, "worker", "b", ttl_seconds=60) is True


async def test_leases_of_different_names_are_held_apart(database):
    assert await take_lease(database, "worker", "a", ttl_seconds=60) is True
    assert await take_lease(database, "other", "b", ttl_seconds=60) is True
