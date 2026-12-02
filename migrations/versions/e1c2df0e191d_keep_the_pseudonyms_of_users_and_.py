"""Keep the pseudonyms of users and projects

Revision ID: e1c2df0e191d
Revises: 5d1c0e7a9b42
Create Date: 2026-12-02 13:01:47.027532

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import libs.storage.sql.tables

# revision identifiers, used by Alembic.
revision: str = "e1c2df0e191d"
down_revision: Union[str, Sequence[str], None] = "5d1c0e7a9b42"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "pseudonyms",
        sa.Column(
            "row_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("subject_id", sa.String(length=24), nullable=False),
        sa.Column("pseudonym", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            libs.storage.sql.tables.UtcDateTime(timezone=True),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("row_id"),
        sa.UniqueConstraint("subject_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("pseudonyms")
