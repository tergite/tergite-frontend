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

from .dtos import (
    CreatedJobResponse,
    Job,
    JobCreate,
    JobDeletion,
    JobQuery,
    JobResult,
    JobStatus,
    JobStatusResponse,
    JobSubmission,
    JobTimestamps,
    JobUpdate,
    TimestampPair,
)
from .service import (
    cancel_job,
    count_job_submitters,
    create_job,
    delete_job,
    delete_jobs,
    erase_user,
    get_job,
    get_latest_many,
    get_readable_job,
    on_startup,
    update_job,
    update_qpu_usage,
)
from .submission import submit_job

SCHEMAS = (Job, JobDeletion)

__all__ = [
    "SCHEMAS",
    "CreatedJobResponse",
    "Job",
    "JobCreate",
    "JobDeletion",
    "delete_jobs",
    "JobQuery",
    "JobResult",
    "JobTimestamps",
    "TimestampPair",
    "JobStatus",
    "JobStatusResponse",
    "JobSubmission",
    "JobUpdate",
    "submit_job",
    "cancel_job",
    "count_job_submitters",
    "create_job",
    "get_latest_many",
    "get_job",
    "get_readable_job",
    "on_startup",
    "delete_job",
    "erase_user",
    "update_job",
    "update_qpu_usage",
]
