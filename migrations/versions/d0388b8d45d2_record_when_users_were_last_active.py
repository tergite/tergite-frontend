"""Record when users were last active

Existing users count as active at the upgrade, so that no inactivity limit erases them on
the day it is set.

Revision ID: d0388b8d45d2
Revises: 33b32c205d0a
Create Date: 2026-12-02 13:15:43.049626

"""

from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import libs.storage.sql.tables

# revision identifiers, used by Alembic.
revision: str = "d0388b8d45d2"
down_revision: Union[str, Sequence[str], None] = "33b32c205d0a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("auth_users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "last_active_at",
                libs.storage.sql.tables.UtcDateTime(timezone=True),
                nullable=True,
            )
        )

    users = sa.table(
        "auth_users",
        sa.column("last_active_at", libs.storage.sql.tables.UtcDateTime(timezone=True)),
    )
    op.execute(users.update().values(last_active_at=datetime.now(timezone.utc)))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("auth_users", schema=None) as batch_op:
        batch_op.drop_column("last_active_at")
