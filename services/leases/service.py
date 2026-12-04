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

"""Taking and releasing leases, so that of several processes one does a piece of work"""

from datetime import timedelta

from libs.storage import Database, DuplicateKeyError
from utils.date_time import get_utc_now

from .dtos import Lease


async def take_lease(
    database: Database, name: str, holder: str, ttl_seconds: float
) -> bool:
    """Takes or renews the lease for ttl_seconds, unless another holder has it

    Args:
        database: the database the leases are kept in
        name: the name of the lease
        holder: who is taking it, unique to the process
        ttl_seconds: how long the lease lasts unless renewed

    Returns:
        whether the holder now has the lease
    """
    now = get_utc_now()
    until = now + timedelta(seconds=ttl_seconds)
    renewed = await database.update_one(
        Lease,
        {"name": name, "$or": [{"holder": holder}, {"until": {"$lte": now}}]},
        {"$set": {"holder": holder, "until": until}},
    )
    if renewed is not None:
        return True
    try:
        await database.insert(Lease, Lease(name=name, holder=holder, until=until))
        return True
    except DuplicateKeyError:
        return False


async def release_lease(database: Database, name: str, holder: str) -> None:
    """Ends the holder's lease now, so that another can take it at once

    Args:
        database: the database the leases are kept in
        name: the name of the lease
        holder: who holds it; a lease someone else holds is left alone
    """
    await database.update_one(
        Lease, {"name": name, "holder": holder}, {"$set": {"until": get_utc_now()}}
    )
