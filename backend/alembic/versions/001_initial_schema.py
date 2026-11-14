"""Initial schema migration."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Users table
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_verified', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('is_admin', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('last_login', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # AI Usage table
    op.create_table(
        'ai_usage',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('model_role', sa.String(length=50), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('model_name', sa.String(length=100), nullable=False),
        sa.Column('input_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('output_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('estimated_cost_usd', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('request_count', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_ai_usage_user_created', 'ai_usage', ['user_id', 'created_at'])

    # Candidate Profiles table
    op.create_table(
        'candidate_profiles',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('location', sa.String(length=255), nullable=True),
        sa.Column('languages', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('cv_language', sa.String(length=10), nullable=False, server_default='en'),
        sa.Column('employment_status', sa.String(length=50), nullable=True),
        sa.Column('linkedin_headline', sa.String(length=255), nullable=True),
        sa.Column('education', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('experience', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('technical_skills', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('certifications', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('publications', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('awards', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('behavioral_traits', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('strengths', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('growth_areas', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('ideal_environment', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('passions', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('target_sectors', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('dealbreakers', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )

    # Resumes table
    op.create_table(
        'resumes',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('content_type', sa.String(length=100), nullable=False),
        sa.Column('extracted_text', sa.Text(), nullable=True),
        sa.Column('is_processed', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('processing_error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_resumes_user_created', 'resumes', ['user_id', 'created_at'])

    # Jobs table
    op.create_table(
        'jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('url', sa.String(length=500), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('company', sa.String(length=255), nullable=True),
        sa.Column('location', sa.String(length=255), nullable=True),
        sa.Column('portal', sa.String(length=50), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('raw_data', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('required_skills', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('preferred_skills', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('experience_years', sa.Integer(), nullable=True),
        sa.Column('education_level', sa.String(length=50), nullable=True),
        sa.Column('languages_required', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('remote_policy', sa.String(length=50), nullable=True),
        sa.Column('salary_range', sa.String(length=100), nullable=True),
        sa.Column('key_responsibilities', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('culture_signals', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('scraped_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('url'),
    )
    op.create_index('ix_jobs_url', 'jobs', ['url'], unique=True)

    # Saved Jobs table
    op.create_table(
        'saved_jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('tags', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('is_viewed', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('overall_score', sa.Integer(), nullable=True),
        sa.Column('verdict', sa.String(length=50), nullable=True),
        sa.Column('technical_score', sa.Integer(), nullable=True),
        sa.Column('experience_score', sa.Integer(), nullable=True),
        sa.Column('behavioral_score', sa.Integer(), nullable=True),
        sa.Column('career_score', sa.Integer(), nullable=True),
        sa.Column('strengths', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('gaps', postgresql.JSONB(), nullable=False, server_default='[]'),
        sa.Column('location_verdict', sa.String(length=50), nullable=True),
        sa.Column('language_gate', sa.String(length=50), nullable=True),
        sa.Column('language_note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_saved_jobs_user_job', 'saved_jobs', ['user_id', 'job_id'], unique=True)
    op.create_index('ix_saved_jobs_user_score', 'saved_jobs', ['user_id', 'overall_score'])

    # Applications table
    op.create_table(
        'applications',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('cover_letter_text', sa.Text(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='draft'),
        sa.Column('applied_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('interview_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_applications_user_job', 'applications', ['user_id', 'job_id'], unique=True)

    # Generated Documents table
    op.create_table(
        'generated_documents',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('document_type', sa.String(length=50), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('latex_source_path', sa.String(length=500), nullable=True),
        sa.Column('content_json', postgresql.JSONB(), nullable=False, server_default='{}'),
        sa.Column('application_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_generated_documents_user_type', 'generated_documents', ['user_id', 'document_type'])
    op.create_index('ix_generated_documents_app', 'generated_documents', ['application_id'])


def downgrade() -> None:
    op.drop_table('generated_documents')
    op.drop_table('applications')
    op.drop_table('saved_jobs')
    op.drop_table('jobs')
    op.drop_table('resumes')
    op.drop_table('candidate_profiles')
    op.drop_table('ai_usage')
    op.drop_table('users')