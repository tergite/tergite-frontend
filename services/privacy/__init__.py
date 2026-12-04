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

"""What MSS keeps about people, and how it lets them go"""

from .dtos import (
    Erasure,
    ErasureConfirmation,
    OAuthAccountRead,
    PrivacySummary,
    Pseudonym,
    UserData,
)
from .exc import UserAdministersProjectsError
from .service import (
    delete_pseudonyms,
    erase_inactive_users,
    erase_user,
    finish_erasures,
    get_pseudonym,
    get_user_data,
    warn_inactive_users,
)

SCHEMAS = (Erasure, Pseudonym)

__all__ = [
    "Erasure",
    "ErasureConfirmation",
    "OAuthAccountRead",
    "PrivacySummary",
    "UserData",
    "get_user_data",
    "Pseudonym",
    "SCHEMAS",
    "UserAdministersProjectsError",
    "delete_pseudonyms",
    "erase_user",
    "erase_inactive_users",
    "finish_erasures",
    "warn_inactive_users",
    "get_pseudonym",
]
