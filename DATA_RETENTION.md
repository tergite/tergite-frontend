# Data retention and privacy

MSS lets a user see and erase the personal data it holds about them, enforces retention
limits on that data, and exports pseudonymised job data, plus device and calibration data,
to JSON Lines files that any shipper can stream to a warehouse. A background process separate from the
server does the periodic work. MSS provides the mechanisms; the lawful basis, the retention
periods and the privacy text are the operator's to set, together with their data protection
officer.

## Decisions

| # | Decision | Taken | Instead |
| --- | --- | --- | --- |
| D1 | How exported changes are captured | The worker reads rows whose `changed_at` is past a stored cursor (step 11), and the jobs service records each deleted job (step 12) | Hooks in `Database`: see "Capturing changes" below |
| D2 | What "anonymised" means | A random pseudonym per user and per project, kept in MSS and deleted on erasure. Until then the warehouse holds pseudonymous personal data; afterwards its rows can no longer be linked to anyone | A keyed hash: nothing can be deleted to break the link, and a leaked key re-identifies every row |
| D3 | Erasing a user who administers a shared project | Refuse with 409 naming the projects until they are transferred | Hand the projects to a platform admin automatically |
| D4 | An erased user's jobs in shared projects | Kept for the project's accounting, with `user_id`, `source`, `result`, `download_url` and `access_token` cleared | Deleted |
| D5 | Inactive accounts | Erased after `inactive_user_days` without a sign-in or token use, after a warning sent 30 days ahead. Unset by default, so an upgrade erases nobody | No inactivity limit |
| D6 | Objection to statistics (needed if the lawful basis is legitimate interest, Art. 21) | A per-user switch: the user's later jobs are exported without a user or project pseudonym | No switch |
| D7 | Job results and circuits in the warehouse | Never exported. They are the user's and the project's research output, and who owns them is for the terms of use to settle, not the export | Export results, once the terms of use grant the operator that right |
| D8 | Where the export goes | Off by default: an operator turns it on by setting `[export] directory`. Append-only JSON Lines files in `[export] directory` (step 13). A shipper on the same machine follows them: `tergdata-client follow` for us (step 14), and Vector, Fluent Bit or Filebeat for anyone else. MSS holds no proprietary code and no plugin interface | A table in MSS's database, or a store at a second database URL. A watcher would then need drivers for MongoDB, PostgreSQL and SQLite, credentials to that database, and its own cursor and clean-up |
| D9 | Bookings of an erased user, on the backends | Ended bookings are kept with `user_id` null, which anonymises them; those not yet ended are deleted, which frees the device | Keep ended bookings under a random id per erased user, so that bookings by one person can still be counted together. That needs a placeholder user row, as `booking.user_id` is a foreign key |

## Capturing changes

Each tick of the worker runs one indexed range query per source:

```python
filter={"changed_at": {"$gt": cursor}}, sort=["changed_at", "job_id"], limit=batch_size
```

| | Cost |
| --- | --- |
| Updates | A query reads only the rows changed since the last tick; an idle tick is one empty index lookup per source. A write pays one more indexed column. Rows reach the warehouse up to one interval late |
| Several changes in one tick | Arrive as one row with the latest state. Nothing is lost for jobs, which keep a timestamp per phase; a device online and offline again within one interval is not seen |
| Deletes | Invisible to a cursor, since a deleted row leaves nothing to read. Of the exported tables only jobs are deleted (`jobs/service.py:289`, `jobs/submission.py:84`, and erasure), so the jobs service records each deletion (step 12) |
| Crashes | The cursor moves only after the batch is appended and flushed to its file, so a crash writes a batch twice rather than losing one |

Hooks in `Database` would also see deletes. They would cost more, though:

- `update_many` and `delete_many` return counts, so a hook must read the matched rows first, on every write.
- A hook that queues an event is not atomic with its write, so a crash between the two loses the event.
- Each uvicorn worker would run its own queue.
- Change streams would avoid all three, but MongoDB, PostgreSQL and SQLite each have a different one or none.

## Conventions

- Each step is one commit, verified before the next. A storage test runs on MongoDB,
  PostgreSQL and SQLite. A route change regenerates `dev/openapi/openapi.json` and
  `ui/src/lib/api/schema.d.ts`. A dashboard step adds Playwright coverage.
- Each service erases and exports its own tables. `services/privacy` sequences erasure,
  `services/export` sequences export, and routes call only those two.
- An exported row never carries an email, a name, a user or project id, a token, a circuit,
  a result or an IP address.
- A new schema follows [docs/storage.md](docs/storage.md) and gets an Alembic revision.
- The users' rights (access, erasure, the statistics switch, the privacy page) are always
  on. Keeping data for the export and enforcing retention limits are opt-in for the
  operator: an absent `[export]` or `[retention]` setting means MSS collects nothing extra
  and deletes nothing extra.

## Steps

### Know what is held

1. **Inventory of personal data**, in `docs/privacy.md`. Steps 4, 5, 9 and 13 implement
   this table; check each row against its schema with grep.

   | Where | Personal fields | Erasure | Exported |
   | --- | --- | --- | --- |
   | `auth_users` | `email`, `hashed_password`, `oauth_accounts` (tokens, account email) | delete | no |
   | `auth_app_tokens` | `user_id`, `title`, `token` | delete the user's | no |
   | `auth_projects` | `user_ids`, `admin_id`; a personal project identifies its owner | personal: delete it and its jobs. Shared: pull from `user_ids`. Admin: D3 | no |
   | `deleted_auth_projects` | `user_ids`, `admin_id`; a personal project's `name` is its owner's username | the user's personal project: delete. Others: pull the id | no |
   | `jobs` | `user_id`, `project_id`, `source` (QASM), `result`, `access_token`, `download_url` | D4 | pseudonymised (step 13) |
   | `notices` | `user_id`, `created_by`, `dismissed_by`, names and emails rendered into `title`, `body`, `context` | delete those addressed to the user or referring to their requests; pull from `dismissed_by`; clear `created_by` | no |
   | `notice_preferences` | `user_id` | delete | no |
   | `requests` | `requester_id`/`_name`, `approver_id`/`_name`, `target_user_ids`, `reason`, emails in `metadata` | delete theirs; clear the approver fields; pull from `target_user_ids` | no |
   | `pseudonyms` (new) | the pseudonym | delete | inside job rows |
   | `devices`, `calibrations_logs` | none | none | whole |
   | each backend's `user` and `booking` tables, and `job.user_id` | `name`, `email`, `user_id` | step 5 (D9) | no |
   | `[export] directory` (new) | pseudonyms in job rows | files deleted after `keep_days` | it is the export |
   | each backend's ended jobs and experiment folders | results, circuits | already deleted `BCC_JOBS_STORE_TTL` (14 days) after the job ends | no |
   | journald → Loki | client IPs in access logs | Loki's retention, documented in step 18 | no |

2. **No emails or names in MSS's logs.** Step 1 found none logged today, so this step adds
   only a guard: a `caplog` test over sign-in, request approval and notice email finds
   neither.

### Erasure and access

3. **Pseudonyms**, in a new `services/privacy/`. The `Pseudonym` schema (`pseudonyms`:
   `subject_id` unique, `pseudonym` a random 128-bit value, `created_at`).
   Only the export (step 13) calls `get_pseudonym(database, subject_id)`, so a
   deployment without an export holds no pseudonyms. It creates one on first use with an
   upsert;
   `delete_pseudonym` deletes it. Verify: storage tests; two concurrent first uses return
   the same pseudonym.

4. **Erasure in MSS.** Each service gets `erase_user(database, user_id)`, doing its rows of
   the step 1 table: auth (users, tokens, projects, deleted projects), jobs, notices and
   requests. `services/privacy.erase_user` works in this order:
   1. Raise `UserAdministersProjectsError` if D3 applies.
   2. Record an `Erasure(user_id, requested_at, pending_backends, completed_at)` in
      `erasures`. Writing it first lets step 9 finish an erasure that crashed halfway.
   3. Run each service's `erase_user`, which is idempotent.
   4. Delete the user's pseudonyms.

   Verify: per-service storage tests; a seeded user holding one of everything leaves
   nothing in any personal column of the step 1 table; their session cookie is refused
   afterwards.

5. **Erasure on the backends.**
   - In tergite-backend, `DELETE /users/{user_id}` deletes the user's bookings that have
     not ended and clears `user_id` on their jobs, both in the column and in `data`.
     Deleting the user row nulls the
     `user_id` of their ended bookings through the foreign key (D9). The route answers
     while the device is offline, as it touches only the database.
   - Erasing also cancels the user's jobs that have not ended, as deleting a user did
     before. The user's own `DELETE /me` on the backend keeps refusing while the device is
     offline. Both were confirmed on 2026-12-02.
   - In MSS, `services/privacy.erase_user` calls that route on every backend, through the
     existing `BccClient.delete_user`. It removes each backend that answers from
     `pending_backends`.

   Verify:
   - a backend test of the route, on SQLite and PostgreSQL. SQLite enforces foreign keys
     only with `PRAGMA foreign_keys = ON`, so the test checks that ended bookings end up
     with a null `user_id`;
   - an MSS test with one backend down leaves it pending.

6. **Routes.**
   - `GET /me/data` returns everything step 1 lists for the caller (Art. 15 and 20), as
     JSON: profile without the password hash or OAuth tokens, projects, app-token metadata
     without token values, jobs with their sources and results, requests, notices and
     preferences.
   - `DELETE /me` takes `{"email": "<own email>"}` as confirmation, erases, clears the cookie
     and answers 204.
   - `DELETE /admin/users/{user_id}` does the same for an admin.
   - `UserAdministersProjectsError` maps to 409 with the project names in `api/errors.py`.

   Verify: route tests, including the 409, another user's data missing from the export,
   and the dead cookie.

### The worker and retention

7. **`User.last_active_at`**, shown on the profile and the admin's user list.
   - Signing in sets it: `libs/authlib` takes an `on_sign_in(user)` callback, which `api/`
     wires to `services/auth`.
   - Authenticating with an app token sets it too, at most once a day per user. That way
     an SDK-only user counts as active without a write per request. This is why the field
     is not called `last_login`.
   - The migration sets existing users' value to the migration time.

   Verify: sign-in and token tests; migration test.

8. **`mss work`**, a subcommand of `main.py` that runs periodic tasks in its own process.
   `mss start` runs it in a child process beside the server, as it already runs the
   migration, so the packages need no second service. `mss serve` does not.
   - One worker per database holds a lease in `leases` (`name`, `holder`, `until`), taken
     and renewed with `update_one`. A second worker idles until the lease lapses or is
     released.

   Verify: two workers in a test, only one runs tasks; a stopped worker hands over at once.

9. **Retention tasks**, in the worker:
   - Hourly, repeat every erasure not yet complete: one cut short, or one a backend
     missed. A backup restored from before an erasure needs it repeated by hand, as the
     backup has no record of it; docs/privacy.md says so.
   - Daily, warn users inactive for `inactive_user_days - inactive_warning_days`, with a
     new `ACCOUNT_INACTIVE` notice and email. Erase those inactive for
     `inactive_user_days` whose warning is at least `inactive_warning_days` old, so no one
     is erased unwarned (D5).
   - Daily, delete requests decided more than `decided_request_days` ago, and deleted
     projects older than `deleted_project_days`.

   Config `[retention]`: `inactive_user_days`, `inactive_warning_days` (default 30),
   `decided_request_days`, `deleted_project_days`. Unset keeps data forever. Verify: tests
   for each task, on each database.

### Export

10. **Statistics opt-out** (D6). `User.is_excluded_from_statistics`, set through the
    existing profile route. Verify: route test.

11. **A cursor that orders.** `updated_at` and `last_calibrated` are ISO strings, and under
    `datetime_precision = "auto"` a time with zero microseconds has none, so `…:00Z` sorts
    after `…:00.5Z`. BCC also sets `last_calibrated` and may backdate it. Add a datetime
    `changed_at`, indexed, set by MSS wherever jobs, devices and calibration logs are
    written: `jobs/service.py`, `devices/service.py` (twice) and calibration's insert. The
    migration backfills it from `updated_at`. Verify: a test writing mixed-precision
    timestamps exports every row once.

12. **Job deletions.** When the export is on, the jobs service records a `JobDeletion`
    (`job_deletions`: `job_id`, `changed_at`, expiring after 30 days) wherever it deletes
    a job, erasure included. Verify: storage tests at each of the three sites, with the
    export on and off.

13. **The export to files**, in a new `services/export/`.
    - It is off unless `[export] directory` is set. The worker then runs no export task,
      writes no file and creates no pseudonym. `mss-config.example.toml` ships the
      section commented out.
    - For each source, a function maps a record to a flat row.
    - A worker task runs every `[export] interval_seconds` (default 60). It reads up to
      `batch_size` rows (default 500) past the source's cursor and appends them to
      `<directory>/<source>/<UTC date>.jsonl`.
    - A cursor in `export_cursors` (`source`, `changed_at`, `last_key`) moves only after
      the file is flushed and synced to disk.
    - Only today's file is ever appended to, so a shipper can treat any earlier file as
      complete.
    - The task deletes files older than `[export] keep_days` (default 7). A shipper that
      falls further behind than that loses rows, and the runbook says so.
    - Config `[export]`: `directory`, `interval_seconds`, `batch_size`, `keep_days`.

    | Source | Row |
    | --- | --- |
    | `jobs` | `job_id`, `user` and `project` pseudonyms (null when opted out), `device`, `status`, `calibration_date`, `created_at`, phase timestamps, estimated and actual duration, shots, circuit count, `meas_level`, `meas_return`, `changed_at` |
    | `job_deletions` | `job_id`, `changed_at` |
    | `devices` | the device record, `changed_at` |
    | `calibrations` | the calibration log record, `changed_at` |

    A job sends one row per change. Read its latest with
    `DISTINCT ON (job_id) … ORDER BY changed_at DESC`. `docs/export.md` documents the
    directory layout and these rows, which together are the contract a shipper relies on.
    It also has a Vector example.

    Verify:
    - each row's keys are exactly the table's;
    - the cursor holds when the write fails, and resumes after a restart;
    - every store;
    - files past `keep_days` are deleted.

14. **`tergdata-client follow <directory>`**, in tergite-data's Python client, alongside
    `push`. MSS has no part in this step.
    - Each file's new lines go to the source named after its folder, with an optional
      `--source-prefix`.
    - It records its offset per file in its own state directory, and only after `settle`
      confirms the batch.
    - It stops following a file once a later date's file exists and it has reached the
      end.
    - `pkg/` gains a systemd unit for it. The operator enrols the machine once with
      `tergdata-client register` and grants the connector write on each source.

    Verify: against `make dev`, follow a directory that MSS's worker writes to; restart the
    follower partway; read each source back with `tergdata.Reader` and find every row
    exactly once.

### Dashboard

15. **Settings → Your data** (`ui/src/pages/settings`).
    - Download my data saves the `GET /me/data` JSON.
    - The statistics switch (step 10).
    - Delete account asks for the user's email. On a 409 it lists the projects, with a
      link to transfer each.

16. **Admin: delete a user**, in `ui/src/pages/admin-control`, with the same confirmation
    and 409 handling, and each user's `last_active_at`.

17. **Privacy page.** `/ui/privacy` renders a public `GET /privacy` built from these:
    - `[privacy]` (`controller`, `contact_email`, optional `notice_url`);
    - the `[retention]` values in force;
    - whether the export is configured.

    The login page and the footer link to it. The dashboard sets only the strictly
    necessary auth cookie, so it needs no consent banner. Keep it free of third-party
    analytics.

### Documentation

18. **Docs and changelog.**
    - `docs/privacy.md` gains the operator's record of processing (Art. 30): purposes,
      lawful bases left for the operator, recipients, retention.
    - `docs/deployment.md` covers the worker unit, the export directory and its
      shipper, and setting Loki's retention.
    - `DESIGN.md`'s code map gains `services/privacy`, `services/export` and the worker.
    - `CHANGELOG.md` gets `Added` entries under `[Unreleased]`, in both repos.

## Outside this repo

- **tergite-backend:** step 5's route change, on its `feature/data-retention` branch. MSS's
  erasure calls it, so its release goes out before or with MSS's.
- **tergite-data:** step 14's `follow` verb, on its `feature/follow` branch, reaches
  operators with the next release of its Python client. Retention per source already
  exists: the sources' owner sets it.
- **Legal:** the lawful basis, the retention numbers, the privacy text and D7's terms of
  use, with the DPO.
