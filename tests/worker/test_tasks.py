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

"""The worker's tasks: the ones the config asks for, and only those"""

import pytest
from pydantic import ValidationError

from utils.config import ExportConfig, RetentionConfig
from worker import get_tasks


def test_finishing_erasures_is_always_a_task():
    tasks = get_tasks(None, [], RetentionConfig())

    assert [task.name for task in tasks] == ["finish erasures"]


def test_each_retention_limit_set_adds_its_tasks():
    retention = RetentionConfig(
        inactive_user_days=730, decided_request_days=365, deleted_project_days=365
    )

    tasks = get_tasks(None, [], retention)

    assert [task.name for task in tasks] == [
        "finish erasures",
        "warn inactive users",
        "erase inactive users",
        "delete decided requests",
        "delete deleted projects",
    ]


def test_an_export_directory_adds_the_export_and_its_cleanup():
    tasks = get_tasks(
        None, [], RetentionConfig(), export_config=ExportConfig(directory="exports")
    )

    assert [task.name for task in tasks] == [
        "finish erasures",
        "export",
        "delete old export files",
    ]


def test_an_inactive_user_must_be_warned_before_their_erasure():
    with pytest.raises(ValidationError):
        RetentionConfig(inactive_user_days=30, inactive_warning_days=30)
