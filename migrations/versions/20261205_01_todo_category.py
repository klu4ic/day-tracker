"""todo category: work or personal

Revision ID: 20261205_01
Revises: 20261127_03
Create Date: 2026-12-05
"""
from typing import Optional, Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261205_01"
down_revision: Optional[str] = "20261127_03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Plain ADD COLUMN with a default: no table rebuild, existing todos become personal.
    op.add_column("todos", sa.Column("category", sa.String(16), nullable=False, server_default="personal"))


def downgrade() -> None:
    with op.batch_alter_table("todos") as batch:
        batch.drop_column("category")
