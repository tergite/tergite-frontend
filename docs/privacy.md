# Privacy

What personal data MSS and its backends hold, why, and how long they keep it today. It is
for an operator answering a user's request or writing their record of processing, and for a
contributor adding a field. A field that holds personal data gets a row here in the same
change.

MSS has no way yet to delete a user, so "forever" below means until someone deletes the
record by hand.

## In MSS's database

| Table | Personal data | Why | Kept |
| --- | --- | --- | --- |
| `auth_users` | `email`; each OAuth account's `account_id`, `account_email`, `access_token` and `refresh_token`; `hashed_password`, a random one on users from before OAuth-only sign-in | signing in; addressing notice emails | forever |
| `auth_app_tokens` | `user_id`, `title` (the user's own text), `token` | authenticating the SDK | until the user deletes the token; an expired token stays |
| `auth_projects` | `admin_id`, `user_ids`; a personal project's `name` is its owner's username, the part of their email before the `@`; `description` (the requester's own text) | access to QPU time | while the project exists |
| `deleted_auth_projects` | as `auth_projects` | keeping a deleted project's record | forever |
| `jobs` | `user_id`, `project_id`; `source`, the OpenQASM of a dashboard job; `result`; `access_token`; `download_url` | running jobs, showing them, accounting QPU time | forever |
| `notices` | `user_id`, `created_by`, `dismissed_by`; names and emails in `title`, `body` and `context`, e.g. `requester_name`, `approver_name`, `admin_email` | telling users about requests and changes | `[notices] retention_days`, default 90 |
| `notice_preferences` | `user_id` | the user's email choices | forever |
| `requests` | `requester_id` and `requester_name`, `approver_id` and `approver_name`, `target_user_ids`, `reason` (the requester's own text), emails in `metadata` (`admin_email`, `user_emails`) | deciding requests for projects, time and access | forever |

`requester_name`, `approver_name` and the names in notices are usernames. These tables hold
none: `auth_roles`, `devices`, `calibrations`, `calibrations_logs`, `device_connections`,
`switched_off_devices`, `bcc_nonces`, `notice_templates`.

## On each backend

| Where | Personal data | Kept |
| --- | --- | --- |
| `user` | `id`, the MSS user id; `name` and `email`, placeholders (`User-<id>`, a random address) unless an MSS admin created the user with real ones | until MSS asks the backend to delete the user |
| `booking` | `user_id` | forever |
| `job` | `user_id`, in its column and in `data` | `BCC_JOBS_STORE_TTL` after the job ends, default 14 days |
| the job's files: its upload, its preprocessed metadata, its logfile and its experiment folder | the circuits and their results | deleted with the job |

## Outside the databases

| Where | Personal data | Kept |
| --- | --- | --- |
| MSS's access log, on standard output, which `config.alloy` ships to Loki | each request's client IP, taken from `X-Forwarded-For` behind a trusted proxy, and its path | Loki's retention |
| The browser | the auth cookie, `[auth] cookie_name`. The dashboard's local storage holds only the light or dark theme | the cookie until sign-out or `[auth] jwt_ttl` |

MSS's own log messages name no user by email or username.
