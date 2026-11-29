"""add notification dedup_key and enforce unique automation execution dedup_key

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-11-30 04:06:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5e6f7a8b9c0'
down_revision: Union[str, None] = 'c4d5e6f7a8b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add dedup_key column to notifications table
    op.add_column(
        'notifications',
        sa.Column('dedup_key', sa.String(length=255), nullable=True)
    )
    op.create_index(
        op.f('ix_notifications_dedup_key'),
        'notifications',
        ['dedup_key'],
        unique=False
    )
    # Create partial unique index on (user_id, dedup_key) where dedup_key IS NOT NULL
    op.create_index(
        'uq_notifications_user_dedup',
        'notifications',
        ['user_id', 'dedup_key'],
        unique=True,
        postgresql_where=sa.text('dedup_key IS NOT NULL'),
        sqlite_where=sa.text('dedup_key IS NOT NULL')
    )

    # 2. Upgrade ix_auto_exec_rule_dedup on automation_executions to partial unique index
    op.drop_index('ix_auto_exec_rule_dedup', table_name='automation_executions')
    op.create_index(
        'ix_auto_exec_rule_dedup',
        'automation_executions',
        ['rule_id', 'dedup_key'],
        unique=True,
        postgresql_where=sa.text('dedup_key IS NOT NULL'),
        sqlite_where=sa.text('dedup_key IS NOT NULL')
    )


def downgrade() -> None:
    # 1. Revert automation_executions index to non-unique
    op.drop_index('ix_auto_exec_rule_dedup', table_name='automation_executions')
    op.create_index(
        'ix_auto_exec_rule_dedup',
        'automation_executions',
        ['rule_id', 'dedup_key'],
        unique=False
    )

    # 2. Revert notifications changes
    op.drop_index('uq_notifications_user_dedup', table_name='notifications')
    op.drop_index(op.f('ix_notifications_dedup_key'), table_name='notifications')
    op.drop_column('notifications', 'dedup_key')
