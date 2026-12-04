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

"""The privacy service's errors"""

from typing import Sequence

from utils.exc import ConflictError


class UserAdministersProjectsError(ConflictError):
    """A user cannot be erased while they administer projects other than their own"""

    def __init__(self, project_names: Sequence[str]):
        self.project_names = list(project_names)
        super().__init__(
            "transfer these projects to another admin first: "
            + ", ".join(self.project_names)
        )
