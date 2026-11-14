"""Add auto-apply tables and settings."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # User Auto-Apply Settings table
    op.create_table(
        'user_auto_apply_settings',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('auto_apply_enabled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('min_overall_score', sa.Integer(), nullable=False, server_default='70'),
        sa.Column('min_technical_score', sa.Integer(), nullable=False, server_default='60'),
        sa.Column('min_experience_score', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('require_location_match', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('require_employment_type_match', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('require_visa_sponsorship', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('excluded_keywords', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('excluded_companies', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('excluded_portals', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('auto_generate_cv', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('auto_generate_cover_letter', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('auto_generate_interview_prep', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('max_applications_per_day', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('max_applications_per_week', sa.Integer(), nullable=False, server_default='50'),
        sa.Column('require_manual_review_for_unsupported_portals', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('skip_jobs_with_captcha', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('skip_jobs_with_legal_declarations', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('skip_jobs_missing_mandatory_fields', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index('ix_user_auto_apply_settings_user', 'user_auto_apply_settings', ['user_id'])

    # Auto-Apply Logs table
    op.create_table(
        'auto_apply_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('application_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('previous_status', sa.String(length=50), nullable=True),
        sa.Column('eligibility_passed', sa.Boolean(), nullable=True),
        sa.Column('eligibility_reasons', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('eligibility_details', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('job_score', sa.Integer(), nullable=True),
        sa.Column('min_score_threshold', sa.Integer(), nullable=True),
        sa.Column('portal_provider', sa.String(length=50), nullable=True),
        sa.Column('portal_url', sa.Text(), nullable=True),
        sa.Column('portal_application_id', sa.String(length=255), nullable=True),
        sa.Column('submission_response', postgresql.JSONB(), nullable=True),
        sa.Column('cv_document_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('cover_letter_document_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('error_stage', sa.String(length=50), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('max_retries', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['cv_document_id'], ['generated_documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['cover_letter_document_id'], ['generated_documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_auto_apply_logs_user_status', 'auto_apply_logs', ['user_id', 'status'])
    op.create_index('ix_auto_apply_logs_job_user', 'auto_apply_logs', ['job_id', 'user_id'], unique=True)
    op.create_index('ix_auto_apply_logs_created', 'auto_apply_logs', ['created_at'])


def downgrade() -> None:
    op.drop_table('auto_apply_logs')
    op.drop_table('user_auto_apply_settings')