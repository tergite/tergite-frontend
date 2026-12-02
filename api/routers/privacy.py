# This code is part of Tergite
#
# (C) Chalmers Next Labs AB 2026
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

"""Router for what anyone may know about how this service handles personal data"""

from fastapi import APIRouter

import settings
from services.privacy import PrivacySummary

router = APIRouter(prefix="/privacy", tags=["privacy"])


@router.get("")
async def get_privacy_summary() -> PrivacySummary:
    """Gets who answers for the personal data this service holds, how long it keeps it, and
    whether it exports it; open to anyone, as a user must be able to read it before signing in

    Returns:
        the summary of the service's configuration
    """
    return PrivacySummary.from_config(settings.CONFIG)
