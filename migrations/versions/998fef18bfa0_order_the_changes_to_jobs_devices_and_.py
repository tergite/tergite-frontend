"""Order the changes to jobs, devices and calibration logs

Each row's changed_at starts as its updated_at, or the time of the upgrade if that is
missing or unreadable.

Revision ID: 998fef18bfa0
Revises: 10532492776a
Create Date: 2026-12-02 13:27:26.104159

"""

from datetime import datetime, timezone
from typing import Optional, Sequence, Union

import sqlalchemy as sa
from alembic import op

import libs.storage.sql.tables

# revision identifiers, used by Alembic.
revision: str = "998fef18bfa0"
down_revision: Union[str, Sequence[str], None] = "10532492776a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = ("calibrations_logs", "devices", "jobs")
_BATCH_SIZE = 1000


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("calibrations_logs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "changed_at",
                libs.storage.sql.tables.UtcDateTime(timezone=True),
                nullable=True,
            )
        )
        batch_op.create_index(
            "ix_calibrations_logs_changed_at", ["changed_at"], unique=False
        )

    with op.batch_alter_table("devices", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "changed_at",
                libs.storage.sql.tables.UtcDateTime(timezone=True),
                nullable=True,
            )
        )
        batch_op.create_index("ix_devices_changed_at", ["changed_at"], unique=False)

    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "changed_at",
                libs.storage.sql.tables.UtcDateTime(timezone=True),
                nullable=True,
            )
        )
        batch_op.create_index("ix_jobs_changed_at", ["changed_at"], unique=False)

    for table in _TABLES:
        _fill_changed_at(table)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.drop_index("ix_jobs_changed_at")
        batch_op.drop_column("changed_at")

    with op.batch_alter_table("devices", schema=None) as batch_op:
        batch_op.drop_index("ix_devices_changed_at")
        batch_op.drop_column("changed_at")

    with op.batch_alter_table("calibrations_logs", schema=None) as batch_op:
        batch_op.drop_index("ix_calibrations_logs_changed_at")
        batch_op.drop_column("changed_at")


def _fill_changed_at(table_name: str) -> None:
    """Sets each row's changed_at from its updated_at, a batch of rows at a time"""
    table = sa.table(
        table_name,
        sa.column("row_id", sa.BigInteger()),
        sa.column("updated_at", sa.String()),
        sa.column("changed_at", libs.storage.sql.tables.UtcDateTime(timezone=True)),
    )
    connection = op.get_bind()
    now = datetime.now(timezone.utc)
    rows = connection.execute(sa.select(table.c.row_id, table.c.updated_at)).all()
    for start in range(0, len(rows), _BATCH_SIZE):
        values = [
            {"key": row_id, "value": _parse_timestamp(updated_at) or now}
            for row_id, updated_at in rows[start : start + _BATCH_SIZE]
        ]
        connection.execute(
            table.update()
            .where(table.c.row_id == sa.bindparam("key"))
            .values(changed_at=sa.bindparam("value")),
            values,
        )


def _parse_timestamp(timestamp: Optional[str]) -> Optional[datetime]:
    """The timestamp as an aware datetime, or None if it is missing or unreadable"""
    try:
        parsed = datetime.fromisoformat(timestamp)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
