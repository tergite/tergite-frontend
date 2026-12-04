"""Keep the leases that let one worker run the tasks

Revision ID: e81b32866e9f
Revises: d0388b8d45d2
Create Date: 2026-12-02 13:19:02.189682

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

import libs.storage.sql.tables

# revision identifiers, used by Alembic.
revision: str = "e81b32866e9f"
down_revision: Union[str, Sequence[str], None] = "d0388b8d45d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "leases",
        sa.Column(
            "row_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("holder", sa.String(), nullable=True),
        sa.Column(
            "until", libs.storage.sql.tables.UtcDateTime(timezone=True), nullable=True
        ),
        sa.PrimaryKeyConstraint("row_id"),
        sa.UniqueConstraint("name"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("leases")
