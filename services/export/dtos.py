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

"""The rows the export writes, and where it is up to"""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel

from libs.storage import Schema, StorageSpec
from services.jobs import Job, JobResult, JobTimestamps, TimestampPair


class ExportCursor(Schema):
    """How far the export has read a source: the last record it wrote, in the order it
    reads them"""

    __storage__ = StorageSpec(table="export_cursors", key="source", unique=("source",))

    source: str
    changed_at: datetime
    last_key: str


class JobRow(BaseModel):
    """A job as the export writes it: what it did, never who it was or what it ran"""

    job_id: str
    user: Optional[str]
    project: Optional[str]
    device: str
    status: str
    calibration_date: str
    created_at: Optional[str]
    registration_started: Optional[datetime]
    registration_finished: Optional[datetime]
    pre_processing_started: Optional[datetime]
    pre_processing_finished: Optional[datetime]
    execution_started: Optional[datetime]
    execution_finished: Optional[datetime]
    post_processing_started: Optional[datetime]
    post_processing_finished: Optional[datetime]
    final_started: Optional[datetime]
    final_finished: Optional[datetime]
    estimated_duration: Optional[float]
    actual_duration: Optional[float]
    shots: Optional[int]
    circuit_count: Optional[int]
    meas_level: Optional[Literal[1, 2]]
    meas_return: Optional[Literal["single", "avg"]]
    changed_at: datetime

    @classmethod
    def from_job(
        cls, job: Job, user: Optional[str], project: Optional[str]
    ) -> "JobRow":
        """Gets the row of the job

        Args:
            job: the job
            user: the pseudonym of its user; None for none, or one excluded
            project: the pseudonym of its project; None for none, or one of a user excluded

        Returns:
            the row
        """
        timestamps = job.timestamps or JobTimestamps()
        registration = timestamps.registration or TimestampPair()
        pre_processing = timestamps.pre_processing or TimestampPair()
        execution = timestamps.execution or TimestampPair()
        post_processing = timestamps.post_processing or TimestampPair()
        final = timestamps.final or TimestampPair()
        # the source and the result both say how it ran; an older backend's result does not
        run = job.source or job.result or JobResult()
        return cls(
            job_id=job.job_id,
            user=user,
            project=project,
            device=job.device,
            status=job.status,
            calibration_date=job.calibration_date,
            created_at=job.created_at,
            registration_started=registration.started,
            registration_finished=registration.finished,
            pre_processing_started=pre_processing.started,
            pre_processing_finished=pre_processing.finished,
            execution_started=execution.started,
            execution_finished=execution.finished,
            post_processing_started=post_processing.started,
            post_processing_finished=post_processing.finished,
            final_started=final.started,
            final_finished=final.finished,
            estimated_duration=job.estimated_duration,
            actual_duration=job.actual_duration,
            shots=run.shots,
            circuit_count=_count_circuits(job),
            meas_level=run.meas_level,
            meas_return=run.meas_return,
            changed_at=job.changed_at,
        )


def _count_circuits(job: Job) -> Optional[int]:
    """How many circuits the job ran, from its source or else its result"""
    if job.source is not None:
        return len(job.source.circuits)
    if job.result is not None and job.result.circuits is not None:
        return len(job.result.circuits)
    return None
