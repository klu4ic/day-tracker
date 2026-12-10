"""todo details: energy level, time estimate, tag

Revision ID: 20261210_02
Revises: 20261210_01
Create Date: 2026-12-10
"""
from typing import Optional, Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_02"
down_revision: Optional[str] = "20261210_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Plain nullable ADD COLUMNs: no table rebuild.
    op.add_column("todos", sa.Column("energy", sa.Integer(), nullable=True))
    op.add_column("todos", sa.Column("minutes", sa.Integer(), nullable=True))
    op.add_column("todos", sa.Column("tag", sa.String(32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("todos") as batch:
        batch.drop_column("tag")
        batch.drop_column("minutes")
        batch.drop_column("energy")
