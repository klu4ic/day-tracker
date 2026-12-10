"""todo inbox: todos without a day

Revision ID: 20261210_01
Revises: 20261205_01
Create Date: 2026-12-10
"""
from typing import Optional, Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_01"
down_revision: Optional[str] = "20261205_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite cannot drop NOT NULL in place: batch mode rebuilds the table, keeping data and the index.
    with op.batch_alter_table("todos") as batch:
        batch.alter_column("day", existing_type=sa.Date(), nullable=True)
        batch.alter_column("original_day", existing_type=sa.Date(), nullable=True)


def downgrade() -> None:
    # Inbox todos have no day to fall back to; park them on the day they were created.
    op.execute("UPDATE todos SET day = date(created_at) WHERE day IS NULL")
    op.execute("UPDATE todos SET original_day = day WHERE original_day IS NULL")
    with op.batch_alter_table("todos") as batch:
        batch.alter_column("original_day", existing_type=sa.Date(), nullable=False)
        batch.alter_column("day", existing_type=sa.Date(), nullable=False)
