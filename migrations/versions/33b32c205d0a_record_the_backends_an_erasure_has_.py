"""Record the backends an erasure has still to reach

Revision ID: 33b32c205d0a
Revises: 7fac2d05c12d
Create Date: 2026-12-02 13:10:10.926992

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "33b32c205d0a"
down_revision: Union[str, Sequence[str], None] = "7fac2d05c12d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("erasures", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("pending_backends", sa.JSON(none_as_null=True), nullable=True)
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("erasures", schema=None) as batch_op:
        batch_op.drop_column("pending_backends")
