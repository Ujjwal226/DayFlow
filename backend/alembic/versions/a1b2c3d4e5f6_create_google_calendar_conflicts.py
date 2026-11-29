"""create google calendar conflicts table

Revision ID: a1b2c3d4e5f6
Revises: f6a7b8c9d0e1
Create Date: 2026-11-13 12:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'f6a7b8c9d0e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'google_calendar_conflicts',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('connection_id', sa.Uuid(), nullable=False),
        sa.Column('local_event_id', sa.Uuid(), nullable=True),
        sa.Column('google_event_id', sa.String(length=255), nullable=False),
        sa.Column('google_calendar_id', sa.String(length=255), nullable=False),
        sa.Column('conflict_type', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=32), server_default='PENDING', nullable=False),
        sa.Column('resolution_choice', sa.String(length=32), nullable=True),
        sa.Column('local_snapshot', sa.Text(), nullable=False),
        sa.Column('remote_snapshot', sa.Text(), nullable=False),
        sa.Column('remote_etag', sa.String(length=255), nullable=True),
        sa.Column('remote_updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('detected_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['connection_id'], ['google_calendar_connections.id'], name='fk_gcal_conflicts_conn_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['local_event_id'], ['calendar_events.id'], name='fk_gcal_conflicts_event_id', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_gcal_conflicts_user_id', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_gcal_conflicts_conn_google_event', 'google_calendar_conflicts', ['connection_id', 'google_event_id'], unique=False)
    op.create_index('ix_gcal_conflicts_user_status', 'google_calendar_conflicts', ['user_id', 'status'], unique=False)
    op.create_index(op.f('ix_google_calendar_conflicts_connection_id'), 'google_calendar_conflicts', ['connection_id'], unique=False)
    op.create_index(op.f('ix_google_calendar_conflicts_google_event_id'), 'google_calendar_conflicts', ['google_event_id'], unique=False)
    op.create_index(op.f('ix_google_calendar_conflicts_local_event_id'), 'google_calendar_conflicts', ['local_event_id'], unique=False)
    op.create_index(op.f('ix_google_calendar_conflicts_status'), 'google_calendar_conflicts', ['status'], unique=False)
    op.create_index(op.f('ix_google_calendar_conflicts_user_id'), 'google_calendar_conflicts', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('google_calendar_conflicts')
