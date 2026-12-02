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

"""The pseudonyms of users and projects, on each database"""

import asyncio

import pytest

from libs.storage import Database, generate_id
from services.privacy import (
    SCHEMAS,
    Pseudonym,
    delete_pseudonyms,
    get_pseudonym,
)


@pytest.fixture
async def database(database_url):
    database = Database(database_url, schemas=SCHEMAS)
    await database.setup()
    yield database
    await database.close()


async def test_a_subject_keeps_its_pseudonym(database):
    subject_id = generate_id()

    first = await get_pseudonym(database, subject_id)
    second = await get_pseudonym(database, subject_id)

    assert first == second
    assert len(first) == 32
    assert first != subject_id


async def test_each_subject_gets_its_own_pseudonym(database):
    pseudonyms = {await get_pseudonym(database, generate_id()) for _ in range(3)}

    assert len(pseudonyms) == 3


async def test_concurrent_first_uses_get_one_pseudonym(database):
    subject_id = generate_id()

    pseudonyms = await asyncio.gather(
        *(get_pseudonym(database, subject_id) for _ in range(5))
    )

    assert len(set(pseudonyms)) == 1
    assert await database.count(Pseudonym, {"subject_id": subject_id}) == 1


async def test_a_deleted_pseudonym_is_replaced_by_a_new_one(database):
    subject_id = generate_id()
    kept_id = generate_id()
    first = await get_pseudonym(database, subject_id)
    kept = await get_pseudonym(database, kept_id)

    deleted = await delete_pseudonyms(database, [subject_id])

    assert deleted == 1
    assert await get_pseudonym(database, subject_id) != first
    assert await get_pseudonym(database, kept_id) == kept
