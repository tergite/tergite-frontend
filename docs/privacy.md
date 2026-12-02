# Privacy

What personal data MSS and its backends hold, why, and how long they keep it today. It is
for an operator answering a user's request or writing their record of processing, and for a
contributor adding a field. A field that holds personal data gets a row here in the same
change.

"Forever" below means until the user is erased, or until a `[retention]` limit, which the
operator opts into, deletes it.

## What users are told

The dashboard's `/ui/data-handling` page, linked from the login page and the footer, tells
anyone, signed in or not, how this deployment handles their data. It is built from
`GET /privacy`:

- `[privacy]`: `controller`, `contact_email` and `notice_url`, the operator's full policy;
  without `notice_url` it links the dashboard's `privacy.html`;
- the `[retention]` limits in force, and `[notices] retention_days`;
- whether `[export]` is set.

The dashboard's `privacy.html` and `terms.html` are the operator's own website text; check
that they fit this service before going live.

## A user's rights

| Right | How |
| --- | --- |
| Access and portability | `GET /me/data` returns, as JSON, everything below that is about the user, without their tokens or password hash |
| Objection to statistics | `PATCH /me/profile` with `is_excluded_from_statistics`: their jobs are exported without them |
| Erasure | `DELETE /me/`, with the user's own email as confirmation, or `DELETE /admin/users/{id}` by an admin. It is refused, naming the projects, while the user administers a project other than their personal one |

An erasure is recorded in `erasures` (the user's id, and when it was asked for and
completed) before it starts, along with the backends still to tell. Repeating it finishes
one cut short, and tells a backend that was unreachable. The record is kept, as proof the
erasure was done.

Erasure does not reach the database's backups. A backup from before an erasure brings the
user back when restored: before restoring, list the ids in `erasures`, then erase each
again with `DELETE /admin/users/{id}`.

## Retention limits

Each `[retention]` setting is off unless set. MSS's worker, which `mss start` runs, enforces
them daily, and finishes any erasure cut short or missed by a backend hourly.

| Setting | Deletes |
| --- | --- |
| `inactive_user_days` | erases a user who has not signed in or used an app token for this many days. They are warned by a notice and its email `inactive_warning_days` (default 30) before, and are erased only once warned that long; signing in keeps the account. A user who administers a shared project is not erased, and the worker logs it |
| `decided_request_days` | requests approved or rejected this many days ago |
| `deleted_project_days` | the records of projects deleted this many days ago |

## In MSS's database

| Table | Personal data | Why | Kept | On erasure |
| --- | --- | --- | --- | --- |
| `auth_users` | `email`; each OAuth account's `account_id`, `account_email`, `access_token` and `refresh_token`; `hashed_password`, a random one on users from before OAuth-only sign-in; `last_active_at`, the day they last signed in or used an app token; `is_excluded_from_statistics`, their choice | signing in; addressing notice emails; telling inactive accounts apart | forever, or `inactive_user_days` without activity | deleted |
| `auth_app_tokens` | `user_id`, `title` (the user's own text), `token` | authenticating the SDK | until the user deletes the token; an expired token stays | the user's deleted |
| `auth_projects` | `admin_id`, `user_ids`; a personal project's `name` is its owner's username, the part of their email before the `@`; `description` (the requester's own text) | access to QPU time | while the project exists | their personal project deleted; removed from the others' members |
| `deleted_auth_projects` | as `auth_projects` | keeping a deleted project's record | forever, or `deleted_project_days` | those they administered deleted; removed from the others' members |
| `jobs` | `user_id`, `project_id`; `source`, the OpenQASM of a dashboard job; `result`; `access_token`; `download_url` | running jobs, showing them, accounting QPU time | forever | their personal project's deleted; on other projects kept for accounting, with `user_id`, `source`, `result`, `access_token` and `download_url` cleared |
| `notices` | `user_id`, `created_by`, `dismissed_by`; names and emails in `title`, `body` and `context`, e.g. `requester_name`, `approver_name`, `admin_email` | telling users about requests and changes | `[notices] retention_days`, default 90 | theirs, and every notice about a request naming them, deleted; removed from `dismissed_by` and `created_by` |
| `notice_preferences` | `user_id` | the user's email choices | forever | deleted |
| `requests` | `requester_id` and `requester_name`, `approver_id` and `approver_name`, `target_user_ids`, `reason` (the requester's own text), emails in `metadata` (`admin_email`, `user_emails`) | deciding requests for projects, time and access | forever, or `decided_request_days` after its decision | theirs deleted; removed as approver, target and from metadata; a pending request naming their email deleted |
| `pseudonyms` | the random stand-in for a user or project; only while `[export]` is set | naming users and projects in the export without their ids | forever | the user's and their personal project's deleted, so their exported rows can no longer be linked to anyone |
| `erasures` | `user_id` | proving an erasure, and finishing one cut short | forever | it is the record |

`requester_name`, `approver_name` and the names in notices are usernames. These tables hold
none: `auth_roles`, `devices`, `calibrations`, `calibrations_logs`, `device_connections`,
`switched_off_devices`, `bcc_nonces`, `notice_templates`.

## On each backend

Erasing a user in MSS calls `DELETE /users/{id}` on every backend.

| Where | Personal data | Kept | On erasure |
| --- | --- | --- | --- |
| `user` | `id`, the MSS user id; `name` and `email`, placeholders (`User-<id>`, a random address) unless an MSS admin created the user with real ones | until erased | deleted |
| `booking` | `user_id` | forever | those not yet ended deleted; ended ones kept with no user |
| `job` | `user_id`, in its column and in `data` | `BCC_JOBS_STORE_TTL` after the job ends, default 14 days | those not ended cancelled; `user_id` cleared |
| the job's files: its upload, its preprocessed metadata, its logfile and its experiment folder | the circuits and their results | deleted with the job | deleted with the job |

## Outside the databases

| Where | Personal data | Kept |
| --- | --- | --- |
| `[export] directory` | job rows naming users and projects by pseudonym; see [export.md](export.md) | `[export] keep_days`, default 7 |
| MSS's access log, on standard output, which `config.alloy` ships to Loki | each request's client IP, taken from `X-Forwarded-For` behind a trusted proxy, and its path | Loki's retention |
| The browser | the auth cookie, `[auth] cookie_name`. The dashboard's local storage holds only the light or dark theme | the cookie until sign-out or `[auth] jwt_ttl` |

MSS's own log messages name no user by email or username.


## A record of processing

Article 30 asks the controller for a record of processing. What MSS does fills most of it; the
rows marked *operator* are the operator's to decide.

| Item | For MSS |
| --- | --- |
| Controller and contact | *operator*: `[privacy] controller` and `contact_email` |
| Purposes | running users' jobs on the quantum backends; accounting QPU time per project; deciding requests for projects, time and access; telling users about them; and, with `[export]`, usage statistics |
| Lawful basis | *operator*, e.g. a contract or public task for running jobs, and legitimate interest for statistics, which users may object to in Settings |
| Categories of people | users of the service |
| Categories of data | as the tables above list |
| Recipients | the backends MSS runs jobs on; with `[export]`, the warehouse its shipper sends to |
| Transfers outside the EU/EEA | *operator* |
| Time limits | as the tables above and the `[retention]` limits say |
| Security | sign-in through the institution's OAuth provider; app tokens per project; MSS and backends sign their calls to each other with key pairs |
