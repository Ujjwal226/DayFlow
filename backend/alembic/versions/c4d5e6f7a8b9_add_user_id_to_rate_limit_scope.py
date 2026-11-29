"""add USER_ID to rate_limit_scope enum

Revision ID: c4d5e6f7a8b9
Revises: a1b2c3d4e5f6
Create Date: 2026-11-30 02:46:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4d5e6f7a8b9'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # In PostgreSQL, safely add 'USER_ID' to rate_limit_scope enum
    bind = op.get_bind()
    if bind.engine.name == "postgresql":
        op.execute("ALTER TYPE rate_limit_scope ADD VALUE IF NOT EXISTS 'USER_ID'")


def downgrade() -> None:
    pass
