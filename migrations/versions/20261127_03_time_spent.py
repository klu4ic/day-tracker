"""time spent per task and day

Revision ID: 20261127_03
Revises: 20261127_02
Create Date: 2026-11-27
"""
from typing import Optional, Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261127_03"
down_revision: Optional[str] = "20261127_02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Plain ADD COLUMN with a default: no table rebuild, existing rows get 0.
    op.add_column("day_entries", sa.Column("seconds", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("day_entries") as batch:
        batch.drop_column("seconds")
