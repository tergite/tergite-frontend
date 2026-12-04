# This code is part of Tergite
#
# (C) Chalmers Next Labs AB 2024
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.
from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from libs.storage import Database, Returning
from services import notices
from services.auth.projects.dtos import Project
from services.auth.users.dtos import User
from utils.config import UserRole
from utils.date_time import datetime_to_zulu
from utils.exc import ForbiddenError, NotFoundError

from . import actions
from .dtos import (
    REQUEST_TARGETS,
    CreateProjectMetadata,
    Request,
    RequestPostBody,
    RequestRole,
    RequestStatus,
    RequestTarget,
    RequestType,
    RequestUpdate,
    TransferProjectMetadata,
)

_DECIDED_STATUSES = (RequestStatus.APPROVED, RequestStatus.REJECTED)
ALL_REQ_TYPES = tuple(RequestType)
ALL_REQ_STATUSES = tuple(RequestStatus)


async def create(
    database: Database,
    request_body: RequestPostBody,
    requester: User,
) -> Request:
    """Creates a new user request given the request body, requester_id and request type

    Args:
        database: the database where the requests are stored
        request_body: the POST body of the request
        requester: the user making the request

    Returns:
        the created Request object

    Raises:
        ForbiddenError: operation not permitted on resource {id}
        NotFoundError: project {id} not found
    """
    if not await _has_resource_access(database, request_body, user=requester):
        raise ForbiddenError(
            f"operation not permitted on resource {request_body.resource_id}"
        )

    target_user_ids = await _get_target_user_ids(database, request_body)
    record = Request.from_post_body(
        request_body, requester=requester, target_user_ids=target_user_ids
    )
    await database.insert(Request, record)
    # NOTE: We explicitly notify here instead of in a storage hook because:
    #   - hooks would have hidden the logic to a reader/maintainer in future
    await notices.create_system_notice(
        database,
        user_ids=target_user_ids,
        notice_type=record.notice_type,
        ref_id=record.id,
        ref_type=record.metadata.resource,
        context=record.notice_context,
    )
    return record


async def get_one(database: Database, pk: str, current_user_id: str) -> Request:
    """Gets a single request if the given user is allowed to see it

    Args:
        database: the database where the requests are stored
        pk: the id of the request
        current_user_id: the identifier of the current user

    Returns:
        the Request object

    Raises:
        NotFoundError if the request is not found
    """
    current_user_id = str(current_user_id)
    record = await database.find_one(
        Request,
        filter={
            "id": str(pk),
            "$or": [
                {"target_user_ids": current_user_id},
                {"requester_id": current_user_id},
            ],
        },
    )
    if record is None:
        raise NotFoundError(f"{pk} not found")
    return record


async def get_many(
    database: Database,
    current_user_id: str,
    role: RequestRole,
    statuses: Tuple[RequestStatus, ...] = ALL_REQ_STATUSES,
    request_types: Tuple[RequestType, ...] = ALL_REQ_TYPES,
    sort: Sequence[str] = ("-created_at",),
    skip: int = 0,
    limit: Optional[int] = None,
) -> List[Request]:
    """Gets the requests the current user made, or those awaiting their decision

    Args:
        database: the database where the requests are stored
        current_user_id: the identifier of the current user
        role: "requester" for the user's own requests, "approver" for those targeting them
        statuses: the statuses of request to return. default = ALL_REQ_STATUSES
        request_types: the types of request to return. default = ALL_REQ_TYPES
        sort: the fields to sort by; a leading '-' sorts descending
        skip: the number of matched requests to skip
        limit: the most requests to return; None returns all

    Returns:
        the list of request objects
    """
    user_field = "target_user_ids" if role == "approver" else "requester_id"
    request_filter = {
        user_field: str(current_user_id),
        "status": {"$in": list(statuses)},
        "type": {"$in": list(request_types)},
    }
    return await database.find(
        Request, filter=request_filter, sort=sort, skip=skip, limit=limit
    )


async def update(
    database: Database, pk: str, payload: RequestUpdate, current_user: User
) -> Request:
    """Decides the pending request of the given id that awaits the current user

    Note: only approvers can update a request that has been made.
    Requesters can delete and create another.
    The reasoning is updating it would require we send a new notice
    and the approver might get confused about which is which.

    Note: We don't change the status of finalized requests
    for the same reason of the potential of misalignment. Better
    to make a new request.

    The decision is recorded, on a request still pending, before its side effects, so that
    of two decisions at once only one acts; a failure of the side effects puts the request
    back to pending, so that it can be decided again.

    Args:
        database: the database where the requests are stored
        pk: the id of the request
        payload: the update payload for the request
        current_user: the logged-in user

    Returns:
        the updated request

    Raises:
        NotFoundError: no match found
        NotFoundError: project {id} not found
        NotFoundError: no users of emails {emails}
        ConflictError: a project named '{name}' already exists
    """
    request, decided = await _record_decision(database, pk, current_user, payload)
    if payload.status == RequestStatus.APPROVED:
        try:
            await actions.do_many_actions(database, [request], approver=current_user)
        except BaseException:
            await _restore_pending(database, request)
            raise
    if payload.status in _DECIDED_STATUSES:
        await _clear_approver_notices(database, decided)
        await _notify_requester(database, decided)
    return decided


async def delete_decided_before(database: Database, before: datetime) -> int:
    """Deletes the requests approved or rejected before the given time

    Args:
        database: the database where the requests are stored
        before: the time before which they were decided

    Returns:
        the number of requests deleted
    """
    return await database.delete_many(
        Request,
        {
            "status": {"$in": list(_DECIDED_STATUSES)},
            "updated_at": {"$lt": datetime_to_zulu(before)},
        },
    )


async def find_ids_naming_user(
    database: Database, user_id: str, email: str
) -> List[str]:
    """Finds the requests that name the user: those they made or decided, and those
    whose metadata holds their email

    Args:
        database: the database where the requests are stored
        user_id: the id of the user
        email: the user's email

    Returns:
        the ids of the requests
    """
    made_or_decided = await database.find(
        Request, {"$or": [{"requester_id": user_id}, {"approver_id": user_id}]}
    )
    naming_email = await _find_requests_naming_email(database, email)
    return [request.id for request in [*made_or_decided, *naming_email]]


async def erase_user(database: Database, user_id: str, email: str) -> None:
    """Deletes the user's requests, and strips them from those they decided, were the
    target of, or are named in by email

    A pending request naming them by email is deleted, as it can no longer be done as
    asked; a decided one keeps its record without the email.

    Args:
        database: the database where the requests are stored
        user_id: the id of the user
        email: the user's email
    """
    await database.delete_many(Request, {"requester_id": user_id})
    await database.update_many(
        Request,
        {"approver_id": user_id},
        {"$set": {"approver_id": None, "approver_name": None}},
    )
    await database.update_many(
        Request,
        {"target_user_ids": user_id},
        {"$pull": {"target_user_ids": user_id}},
    )
    for request in await _find_requests_naming_email(database, email):
        await _remove_email(database, request, email)


async def _has_resource_access(
    database: Database, request: RequestPostBody, user: User
) -> bool:
    """Checks if the user has access to the resource they are requesting on

    Args:
        database: the database where the projects are stored
        request: the request post body
        user: the user to check

    Returns:
        True if the user has access to the resource
    """
    if request.type == RequestType.CREATE_PROJECT:
        return user is not None

    elif request.type in (RequestType.CLOSE_PROJECT, RequestType.TRANSFER_PROJECT):
        project = await database.find_one(
            Project,
            {"id": request.resource_id, "admin_id": str(user.id)},
        )
        return project is not None
    elif request.type in (
        RequestType.PROJECT_QPU_SECONDS,
        RequestType.PROJECT_PULSE_ACCESS,
    ):
        project = await database.find_one(
            Project,
            {"id": request.resource_id, "user_ids": str(user.id)},
        )
        return project is not None
    elif request.type == RequestType.PROJECT_ACCESS:
        return user is not None

    return False


async def _get_target_user_ids(
    database: Database, request: RequestPostBody
) -> List[str]:
    """Gets the IDs of users to whom this request is directed

    Args:
        database: the database where the projects are stored
        request: the request post body

    Returns:
        the IDs of the target users

    Raises:
        NotFoundError: project {id} not found
    """
    target = REQUEST_TARGETS[request.type]
    if target == RequestTarget.PROJECT:
        # personal projects answer as missing ones do, so they cannot be probed
        project = await database.find_one(
            Project, {"id": request.resource_id, "is_personal": {"$ne": True}}
        )
        if project is None:
            raise NotFoundError(f"project {request.resource_id} not found")

        return [project.admin_id]

    elif target == RequestTarget.SYSTEM:
        superusers = await database.find(User, filter={"roles": UserRole.ADMIN})
        return [user.id for user in superusers]

    return []


async def _record_decision(
    database: Database, pk: str, approver: User, decision: RequestUpdate
) -> Tuple[Request, Request]:
    """Stores the approver's decision on the request of the given id, if it is pending and
    awaits them, in one update

    Returns:
        the request as it was, and as decided

    Raises:
        NotFoundError: no match found
    """
    # updated_at is never set by the client, so exclude_unset would drop its default
    changes = decision.model_dump(exclude_unset=True)
    changes.update(
        {
            "approver_id": str(approver.id),
            "approver_name": approver.username,
            "updated_at": decision.updated_at,
        }
    )
    request = await database.update_one(
        Request,
        filter={
            "id": str(pk),
            "target_user_ids": str(approver.id),
            "status": RequestStatus.PENDING,
        },
        update={"$set": changes},
        returning=Returning.BEFORE,
    )
    if request is None:
        raise NotFoundError("no match found")
    return request, request.model_copy(update=changes)


async def _restore_pending(database: Database, request: Request) -> None:
    """Puts the request back as it was before it was decided"""
    await database.update_one(
        Request,
        filter={"id": request.id},
        update={
            "$set": request.model_dump(
                include={
                    "status",
                    "approver_id",
                    "approver_name",
                    "rejection_reason",
                    "updated_at",
                }
            )
        },
    )


async def _clear_approver_notices(database: Database, request: Request) -> None:
    """Clears the notices that asked every possible approver to decide the request"""
    await notices.clear_notices_by_reference(
        database, {request.metadata.resource: [request.id]}
    )


async def _notify_requester(database: Database, request: Request) -> None:
    """Tells the requester of the decision on their request"""
    await notices.create_system_notice(
        database,
        user_ids=(request.requester_id,),
        notice_type=request.notice_type,
        ref_id=request.id,
        ref_type=request.metadata.resource,
        context=request.notice_context,
    )


async def _find_requests_naming_email(database: Database, email: str) -> List[Request]:
    """Finds the requests whose metadata holds the email

    The metadata is not a table of its own, so the requests that can hold an email are
    read and searched here.
    """
    requests = await database.find(
        Request,
        {"type": {"$in": [RequestType.CREATE_PROJECT, RequestType.TRANSFER_PROJECT]}},
    )
    return [request for request in requests if _is_email_in_metadata(request, email)]


def _is_email_in_metadata(request: Request, email: str) -> bool:
    """Whether the request's metadata names the email, in any case"""
    metadata = request.metadata
    emails = []
    if isinstance(metadata, (CreateProjectMetadata, TransferProjectMetadata)):
        emails.append(metadata.admin_email)
    if isinstance(metadata, CreateProjectMetadata):
        emails.extend(metadata.user_emails)
    return email.lower() in (item.lower() for item in emails)


async def _remove_email(database: Database, request: Request, email: str) -> None:
    """Deletes a pending request that names the email, or removes the email from a
    decided one"""
    if request.status == RequestStatus.PENDING:
        await database.delete_many(Request, {"id": request.id})
        return

    changes = {}
    if request.metadata.admin_email.lower() == email.lower():
        changes["admin_email"] = ""
    if isinstance(request.metadata, CreateProjectMetadata):
        changes["user_emails"] = [
            item
            for item in request.metadata.user_emails
            if item.lower() != email.lower()
        ]
    metadata = request.metadata.model_copy(update=changes)
    await database.update_many(
        Request, {"id": request.id}, {"$set": {"metadata": metadata.model_dump()}}
    )
