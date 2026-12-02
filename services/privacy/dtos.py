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

"""The records the privacy service keeps"""

from datetime import datetime
from typing import List, Optional

from pydantic import Field

from libs.storage import Id, Schema, StorageSpec
from utils.date_time import get_utc_now


class Pseudonym(Schema):
    """The random stand-in for a user or project in what MSS exports

    Deleting it is what makes the exported rows anonymous.
    """

    __storage__ = StorageSpec(
        table="pseudonyms", key="subject_id", unique=("subject_id",)
    )

    subject_id: Id
    pseudonym: str
    created_at: datetime = Field(default_factory=get_utc_now)


class Erasure(Schema):
    """A user's erasure: recorded before it starts, so that one cut short, or one that a
    backend missed, can be finished"""

    __storage__ = StorageSpec(table="erasures", key="user_id", unique=("user_id",))

    user_id: Id
    requested_at: datetime = Field(default_factory=get_utc_now)
    pending_backends: List[str] = Field(default_factory=list)
    completed_at: Optional[datetime] = None
