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

"""A lease on a piece of work, so that one process at a time does it"""

from datetime import datetime

from libs.storage import Schema, StorageSpec


class Lease(Schema):
    """Who holds the lease of the given name, and until when"""

    __storage__ = StorageSpec(table="leases", key="name", unique=("name",))

    name: str
    holder: str
    until: datetime
