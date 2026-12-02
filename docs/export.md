# The export

MSS can write pseudonymised job, device and calibration data to JSON Lines files, which a
shipper on the same machine sends to a warehouse. It is off until an operator sets
`[export] directory`; until then MSS keeps nothing for it. This page is the contract a
shipper relies on.

## Turning it on

```toml
[export]
directory = "/var/lib/tergite-mss/export"
```

The worker, which `mss start` runs, writes what changed every `interval_seconds` (default
60), `batch_size` rows (default 500) at a time, and deletes files older than `keep_days`
(default 7). A shipper that falls further behind than `keep_days` loses rows.

## The files

```
<directory>/<source>/<UTC date>.jsonl
```

- Each line is one JSON object, ending in `\n`.
- Only today's file is ever appended to, so a file with an earlier date is complete once
  read to its end.
- A batch is on disk before MSS records that it was written. So a crash can write a batch
  twice, but never lose one. Every row carries `changed_at`, so a reader takes the latest
  row per record.

## The sources

| Source | One row per | Fields |
| --- | --- | --- |
| `jobs` | change to a job | `job_id`, `user` and `project` (pseudonyms, or null), `device`, `status`, `calibration_date`, `created_at`, `<phase>_started` and `<phase>_finished` for the phases `registration`, `pre_processing`, `execution`, `post_processing` and `final`, `estimated_duration`, `actual_duration`, `shots`, `circuit_count`, `meas_level`, `meas_return`, `changed_at` |
| `job_deletions` | job MSS deleted | `job_id`, `changed_at` |
| `devices` | change to a device | the device as MSS stores it, without its id |
| `calibrations` | calibration logged | the calibration log as MSS stores it, without its id |

A job's latest state in SQL:

```sql
SELECT DISTINCT ON (job_id) * FROM jobs ORDER BY job_id, changed_at DESC
```

## What a row never holds

No row holds an email, a name, a user or project id, a token, a circuit, a result or an IP
address.

- `user` and `project` are random pseudonyms, the same for a user or project across rows.
- Erasing a user deletes their pseudonym and their personal project's, so their rows
  already exported can no longer be linked to anyone.
- A user who excluded themselves from statistics has their jobs written with both
  pseudonyms null.

See [privacy.md](privacy.md).

## Shippers

| Warehouse | Shipper |
| --- | --- |
| tergite-data | `tergdata-client follow <directory> --source-prefix <prefix>`, after enrolling the machine with `tergdata-client register` and granting the connector write on each prefixed source |
| anything else | a file shipper such as Vector, Fluent Bit or Filebeat |

A sketch for Vector, not run against a warehouse here; check it against your Vector version:

```toml
[sources.mss]
type = "file"
include = ["/var/lib/tergite-mss/export/*/*.jsonl"]
read_from = "beginning"

[transforms.rows]
type = "remap"
inputs = ["mss"]
source = '''
source = split(string!(.file), "/")[-2]
. = parse_json!(string!(.message))
.source = source
'''

[sinks.warehouse]
type = "console"   # replace with your warehouse's sink
inputs = ["rows"]
encoding.codec = "json"
```
