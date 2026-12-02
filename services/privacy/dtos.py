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
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from libs.storage import Id, Schema, StorageSpec
from services.auth import AppToken, AppTokenRead, Project, ProjectRead, User, UserRead
from services.jobs import Job
from services.notices import Notice, NoticeTypeId
from services.requests import Request
from utils.config import AppConfig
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


class OAuthAccountRead(BaseModel):
    """An OAuth account a user signs in with, without its tokens"""

    oauth_name: str
    account_id: str
    account_email: str


class UserData(BaseModel):
    """Everything MSS holds about a user, as they may download it"""

    profile: UserRead
    oauth_accounts: List[OAuthAccountRead]
    projects: List[ProjectRead]
    app_tokens: List[AppTokenRead]
    jobs: List[Job]
    requests: List[Request]
    notices: List[Notice]
    email_preferences: Dict[NoticeTypeId, bool]

    @classmethod
    def from_records(
        cls,
        user: User,
        projects: List[Project],
        app_tokens: List[AppToken],
        jobs: List[Job],
        requests: List[Request],
        notices: List[Notice],
        email_preferences: Dict[NoticeTypeId, bool],
    ) -> "UserData":
        """Gets the user's data from the records MSS holds about them

        Args:
            user: the user
            projects: the projects they are a member of
            app_tokens: their app tokens
            jobs: their jobs
            requests: the requests they made
            notices: the notices addressed to them
            email_preferences: whether they want emails, by notice type

        Returns:
            the user's data, each record in the shape the user may see
        """
        return cls(
            profile=UserRead.model_validate(user),
            oauth_accounts=[
                OAuthAccountRead.model_validate(account, from_attributes=True)
                for account in user.oauth_accounts
            ],
            projects=[
                ProjectRead.model_validate(project, from_attributes=True)
                for project in projects
            ],
            app_tokens=[AppTokenRead.model_validate(token) for token in app_tokens],
            jobs=jobs,
            requests=requests,
            notices=notices,
            email_preferences=email_preferences,
        )


class ErasureConfirmation(BaseModel):
    """A user's confirmation that they want their account erased: their own email"""

    email: str


class PrivacySummary(BaseModel):
    """What the privacy page tells anyone: who answers for the data, how long it is kept,
    and whether it is exported"""

    controller: str
    contact_email: str
    notice_url: str
    notice_days: int
    inactive_user_days: Optional[int]
    inactive_warning_days: int
    decided_request_days: Optional[int]
    deleted_project_days: Optional[int]
    is_exported: bool
    export_keep_days: Optional[int]

    @classmethod
    def from_config(cls, config: AppConfig) -> "PrivacySummary":
        """Gets the summary of what the config sets

        Args:
            config: the app's config

        Returns:
            the summary
        """
        return cls(
            controller=config.privacy.controller,
            contact_email=config.privacy.contact_email,
            notice_url=config.privacy.notice_url,
            notice_days=config.notices.retention_days,
            inactive_user_days=config.retention.inactive_user_days,
            inactive_warning_days=config.retention.inactive_warning_days,
            decided_request_days=config.retention.decided_request_days,
            deleted_project_days=config.retention.deleted_project_days,
            is_exported=config.export is not None,
            export_keep_days=config.export.keep_days if config.export else None,
        )
