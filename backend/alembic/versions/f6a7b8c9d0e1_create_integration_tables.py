"""create integration and intelligence tables (google calendar connection, event mappings, automation rules, executions, and recommendations)

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-11-12 05:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6a7b8c9d0e1'
down_revision: Union[str, None] = 'e5f6a7b8c9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. google_calendar_connections
    op.create_table(
        'google_calendar_connections',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('google_email', sa.String(length=255), nullable=False),
        sa.Column('encrypted_access_token', sa.Text(), nullable=False),
        sa.Column('encrypted_refresh_token', sa.Text(), nullable=True),
        sa.Column('token_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('selected_calendar_id', sa.String(length=255), nullable=True),
        sa.Column('selected_calendar_name', sa.String(length=255), nullable=True),
        sa.Column('sync_enabled', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('sync_token', sa.Text(), nullable=True),
        sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_sync_status', sa.String(length=32), server_default='IDLE', nullable=False),
        sa.Column('last_sync_error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_gcal_conn_user_id', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_gcal_conn_user_id')
    )
    op.create_index(op.f('ix_google_calendar_connections_user_id'), 'google_calendar_connections', ['user_id'], unique=True)

    # 2. google_calendar_event_mappings
    op.create_table(
        'google_calendar_event_mappings',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('connection_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('event_id', sa.Uuid(), nullable=False),
        sa.Column('google_event_id', sa.String(length=255), nullable=False),
        sa.Column('google_calendar_id', sa.String(length=255), nullable=False),
        sa.Column('etag', sa.String(length=255), nullable=True),
        sa.Column('last_synced_hash', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['connection_id'], ['google_calendar_connections.id'], name='fk_gcal_map_conn_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['event_id'], ['calendar_events.id'], name='fk_gcal_map_event_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_gcal_map_user_id', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_gcal_mappings_conn_google_event', 'google_calendar_event_mappings', ['connection_id', 'google_event_id'], unique=True)
    op.create_index('ix_gcal_mappings_user_event', 'google_calendar_event_mappings', ['user_id', 'event_id'], unique=True)
    op.create_index(op.f('ix_google_calendar_event_mappings_connection_id'), 'google_calendar_event_mappings', ['connection_id'], unique=False)
    op.create_index(op.f('ix_google_calendar_event_mappings_event_id'), 'google_calendar_event_mappings', ['event_id'], unique=False)
    op.create_index(op.f('ix_google_calendar_event_mappings_user_id'), 'google_calendar_event_mappings', ['user_id'], unique=False)

    # 3. automation_rules
    op.create_table(
        'automation_rules',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('trigger_type', sa.String(length=64), nullable=False),
        sa.Column('trigger_config', sa.Text(), server_default='{}', nullable=False),
        sa.Column('conditions', sa.Text(), server_default='[]', nullable=False),
        sa.Column('actions', sa.Text(), server_default='[]', nullable=False),
        sa.Column('last_triggered_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('execution_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_auto_rules_user_id', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_automation_rules_user_id'), 'automation_rules', ['user_id'], unique=False)
    op.create_index(op.f('ix_automation_rules_is_active'), 'automation_rules', ['is_active'], unique=False)
    op.create_index(op.f('ix_automation_rules_trigger_type'), 'automation_rules', ['trigger_type'], unique=False)

    # 4. automation_executions
    op.create_table(
        'automation_executions',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('rule_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('trigger_event', sa.String(length=64), nullable=False),
        sa.Column('dedup_key', sa.String(length=255), nullable=True),
        sa.Column('status', sa.String(length=32), server_default='SUCCESS', nullable=False),
        sa.Column('action_results', sa.Text(), server_default='[]', nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('execution_time_ms', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['rule_id'], ['automation_rules.id'], name='fk_auto_exec_rule_id', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_auto_exec_user_id', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_auto_exec_rule_dedup', 'automation_executions', ['rule_id', 'dedup_key'], unique=False)
    op.create_index(op.f('ix_automation_executions_created_at'), 'automation_executions', ['created_at'], unique=False)
    op.create_index(op.f('ix_automation_executions_dedup_key'), 'automation_executions', ['dedup_key'], unique=False)
    op.create_index(op.f('ix_automation_executions_rule_id'), 'automation_executions', ['rule_id'], unique=False)
    op.create_index(op.f('ix_automation_executions_status'), 'automation_executions', ['status'], unique=False)
    op.create_index(op.f('ix_automation_executions_user_id'), 'automation_executions', ['user_id'], unique=False)

    # 5. productivity_recommendations
    op.create_table(
        'productivity_recommendations',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('category', sa.String(length=32), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('evidence', sa.String(length=255), nullable=False),
        sa.Column('suggested_action', sa.String(length=255), nullable=False),
        sa.Column('priority', sa.String(length=16), server_default='MEDIUM', nullable=False),
        sa.Column('dedup_key', sa.String(length=255), nullable=False),
        sa.Column('is_dismissed', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('dismissed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_completed', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_prod_rec_user_id', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_prod_rec_user_dedup', 'productivity_recommendations', ['user_id', 'dedup_key'], unique=True)
    op.create_index('ix_prod_rec_user_dismissed', 'productivity_recommendations', ['user_id', 'is_dismissed'], unique=False)
    op.create_index(op.f('ix_productivity_recommendations_category'), 'productivity_recommendations', ['category'], unique=False)
    op.create_index(op.f('ix_productivity_recommendations_created_at'), 'productivity_recommendations', ['created_at'], unique=False)
    op.create_index(op.f('ix_productivity_recommendations_dedup_key'), 'productivity_recommendations', ['dedup_key'], unique=False)
    op.create_index(op.f('ix_productivity_recommendations_is_dismissed'), 'productivity_recommendations', ['is_dismissed'], unique=False)
    op.create_index(op.f('ix_productivity_recommendations_user_id'), 'productivity_recommendations', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('productivity_recommendations')
    op.drop_table('automation_executions')
    op.drop_table('automation_rules')
    op.drop_table('google_calendar_event_mappings')
    op.drop_table('google_calendar_connections')

