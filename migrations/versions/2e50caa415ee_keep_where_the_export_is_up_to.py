"""Keep where the export is up to

Revision ID: 2e50caa415ee
Revises: 426c1b0ee805
Create Date: 2026-12-02 13:45:30.332789

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import libs.storage.sql.tables

# revision identifiers, used by Alembic.
revision: str = "2e50caa415ee"
down_revision: Union[str, Sequence[str], None] = "426c1b0ee805"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "export_cursors",
        sa.Column(
            "row_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column(
            "changed_at",
            libs.storage.sql.tables.UtcDateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("last_key", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("row_id"),
        sa.UniqueConstraint("source"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("export_cursors")
