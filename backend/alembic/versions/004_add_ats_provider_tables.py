"""Add ATS provider configuration and job-provider mapping tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ATS Provider Configs table
    op.create_table(
        'ats_provider_configs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('provider_type', sa.String(length=50), nullable=False),
        sa.Column('display_name', sa.String(length=100), nullable=False),
        sa.Column('submit_method', sa.String(length=20), nullable=False, server_default='manual'),
        sa.Column('requires_partnership', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('our_credentials_encrypted', sa.Text(), nullable=True),
        sa.Column('our_api_base_url', sa.String(length=500), nullable=True),
        sa.Column('supported_features', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('rate_limits', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('tos_reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('provider_type'),
    )
    op.create_index('ix_ats_provider_configs_active', 'ats_provider_configs', ['is_active'])

    # Job Provider Mapping table
    op.create_table(
        'job_provider_mapping',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('provider_type', sa.String(length=50), nullable=False),
        sa.Column('provider_job_id', sa.String(length=255), nullable=False),
        sa.Column('board_token', sa.String(length=255), nullable=True),
        sa.Column('company_slug', sa.String(length=255), nullable=True),
        sa.Column('detection_confidence', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('detection_reason', sa.Text(), nullable=True),
        sa.Column('is_verified', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['provider_type'], ['ats_provider_configs.provider_type']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_job_provider_mapping_job_provider', 'job_provider_mapping', ['job_id', 'provider_type'], unique=True)
    op.create_index('ix_job_provider_mapping_verified', 'job_provider_mapping', ['is_verified'])


def downgrade() -> None:
    op.drop_table('job_provider_mapping')
    op.drop_table('ats_provider_configs')