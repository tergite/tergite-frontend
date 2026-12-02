"""Let users exclude themselves from statistics

Revision ID: 10532492776a
Revises: e81b32866e9f
Create Date: 2026-12-02 13:25:33.665098

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "10532492776a"
down_revision: Union[str, Sequence[str], None] = "e81b32866e9f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: users may exclude themselves from statistics, which none has yet"""
    with op.batch_alter_table("auth_users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("is_excluded_from_statistics", sa.Boolean(), nullable=True)
        )

    op.execute(sa.text("UPDATE auth_users SET is_excluded_from_statistics = false"))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("auth_users", schema=None) as batch_op:
        batch_op.drop_column("is_excluded_from_statistics")
