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

from .dtos import Pseudonym
from .service import delete_pseudonyms, get_pseudonym

SCHEMAS = (Pseudonym,)

__all__ = ["Pseudonym", "SCHEMAS", "delete_pseudonyms", "get_pseudonym"]
