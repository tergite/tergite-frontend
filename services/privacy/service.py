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

"""Pseudonyms for users and projects"""

import secrets
from typing import Sequence

from libs.storage import Database, DuplicateKeyError, Id
from utils.date_time import get_utc_now

from .dtos import Pseudonym

PSEUDONYM_BYTES = 16


async def get_pseudonym(database: Database, subject_id: Id) -> str:
    """Gets the pseudonym of a user or project, giving it one if it has none

    Args:
        database: the database the pseudonyms are kept in
        subject_id: the id of the user or project

    Returns:
        the pseudonym, the same on every call until it is deleted
    """
    try:
        record = await database.update_one(
            Pseudonym,
            {"subject_id": subject_id},
            {
                "$setOnInsert": {
                    "pseudonym": secrets.token_hex(PSEUDONYM_BYTES),
                    "created_at": get_utc_now(),
                }
            },
            should_upsert=True,
        )
    except DuplicateKeyError:
        # another call inserted it between this one's find and insert
        record = await database.get(Pseudonym, subject_id)
    return record.pseudonym


async def delete_pseudonyms(database: Database, subject_ids: Sequence[Id]) -> int:
    """Deletes the pseudonyms of the given users and projects

    Args:
        database: the database the pseudonyms are kept in
        subject_ids: the ids of the users and projects

    Returns:
        the number of pseudonyms deleted
    """
    return await database.delete_many(
        Pseudonym, {"subject_id": {"$in": list(subject_ids)}}
    )
