"""Record the erasures of users

Revision ID: 7fac2d05c12d
Revises: e1c2df0e191d
Create Date: 2026-12-02 13:05:45.199412

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import libs.storage.sql.tables

# revision identifiers, used by Alembic.
revision: str = "7fac2d05c12d"
down_revision: Union[str, Sequence[str], None] = "e1c2df0e191d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "erasures",
        sa.Column(
            "row_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("user_id", sa.String(length=24), nullable=False),
        sa.Column(
            "requested_at",
            libs.storage.sql.tables.UtcDateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "completed_at",
            libs.storage.sql.tables.UtcDateTime(timezone=True),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("row_id"),
        sa.UniqueConstraint("user_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("erasures")
