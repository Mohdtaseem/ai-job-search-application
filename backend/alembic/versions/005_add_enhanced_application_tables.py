"""Add enhanced application tables

Revision ID: 005
Revises: 004
Create Date: 2026-11-07

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

# revision identifiers, used by Alembic.
revision = '005'
down_revision = '004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Company Research table
    op.create_table(
        'company_research',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True), nullable=False),
        sa.Column('application_id', UUID(as_uuid=True), nullable=False),
        sa.Column('job_id', UUID(as_uuid=True), nullable=False),
        sa.Column('company_name', sa.String(255), nullable=False),
        sa.Column('company_website', sa.Text(), nullable=True),
        sa.Column('company_size', sa.String(100), nullable=True),
        sa.Column('company_industry', sa.String(255), nullable=True),
        sa.Column('company_description', sa.Text(), nullable=True),
        sa.Column('company_mission', sa.Text(), nullable=True),
        sa.Column('company_values', JSONB(), nullable=False, server_default='[]'),
        sa.Column('company_news', JSONB(), nullable=False, server_default='[]'),
        sa.Column('company_culture_notes', sa.Text(), nullable=True),
        sa.Column('company_tech_stack', JSONB(), nullable=False, server_default='[]'),
        sa.Column('company_competitors', JSONB(), nullable=False, server_default='[]'),
        sa.Column('company_social_links', JSONB(), nullable=False, server_default='{}'),
        sa.Column('research_links', JSONB(), nullable=False, server_default='[]'),
        sa.Column('interview_resources', JSONB(), nullable=False, server_default='[]'),
        sa.Column('salary_data', JSONB(), nullable=True),
        sa.Column('ai_summary', sa.Text(), nullable=True),
        sa.Column('ai_key_insights', JSONB(), nullable=False, server_default='[]'),
        sa.Column('ai_interview_tips', JSONB(), nullable=False, server_default='[]'),
        sa.Column('ai_questions_to_ask', JSONB(), nullable=False, server_default='[]'),
        sa.Column('ai_red_flags', JSONB(), nullable=False, server_default='[]'),
        sa.Column('last_researched_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('research_version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('application_id', name='uq_company_research_application'),
    )
    op.create_index('ix_company_research_user_job', 'company_research', ['user_id', 'job_id'], unique=False)
    op.create_index('ix_company_research_application', 'company_research', ['application_id'], unique=False)
    op.create_index('ix_company_research_user', 'company_research', ['user_id'], unique=False)

    # Contacts table
    op.create_table(
        'contacts',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True), nullable=False),
        sa.Column('application_id', UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('phone', sa.String(50), nullable=True),
        sa.Column('linkedin_url', sa.Text(), nullable=True),
        sa.Column('title', sa.String(255), nullable=True),
        sa.Column('department', sa.String(255), nullable=True),
        sa.Column('contact_type', sa.String(50), nullable=False, server_default='other'),
        sa.Column('is_primary', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('last_contacted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('next_contact_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('contact_frequency_days', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('how_met', sa.Text(), nullable=True),
        sa.Column('interaction_history', JSONB(), nullable=False, server_default='[]'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_contacts_application_primary', 'contacts', ['application_id', 'is_primary'], unique=False)
    op.create_index('ix_contacts_application', 'contacts', ['application_id'], unique=False)
    op.create_index('ix_contacts_user', 'contacts', ['user_id'], unique=False)

    # Application Reminders table
    op.create_table(
        'application_reminders',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True), nullable=False),
        sa.Column('application_id', UUID(as_uuid=True), nullable=False),
        sa.Column('contact_id', UUID(as_uuid=True), nullable=True),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('reminder_type', sa.String(50), nullable=False, server_default='follow_up'),
        sa.Column('status', sa.String(50), nullable=False, server_default='pending'),
        sa.Column('due_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('reminder_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('snoozed_until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_recurring', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('recurrence_rule', sa.String(100), nullable=True),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['contact_id'], ['contacts.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_application_reminders_user_due', 'application_reminders', ['user_id', 'due_date'], unique=False)
    op.create_index('ix_application_reminders_status_due', 'application_reminders', ['status', 'due_date'], unique=False)
    op.create_index('ix_application_reminders_application', 'application_reminders', ['application_id'], unique=False)
    op.create_index('ix_application_reminders_user', 'application_reminders', ['user_id'], unique=False)

    # Application Checklist table
    op.create_table(
        'application_checklist',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True), nullable=False),
        sa.Column('application_id', UUID(as_uuid=True), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(50), nullable=False, server_default='documents'),
        sa.Column('is_completed', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_by', UUID(as_uuid=True), nullable=True),
        sa.Column('is_required', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('due_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('document_id', UUID(as_uuid=True), nullable=True),
        sa.Column('external_url', sa.Text(), nullable=True),
        sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_id'], ['generated_documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_application_checklist_app_category', 'application_checklist', ['application_id', 'category'], unique=False)
    op.create_index('ix_application_checklist_app_order', 'application_checklist', ['application_id', 'sort_order'], unique=False)
    op.create_index('ix_application_checklist_application', 'application_checklist', ['application_id'], unique=False)
    op.create_index('ix_application_checklist_user', 'application_checklist', ['user_id'], unique=False)

    # Application History table
    op.create_table(
        'application_history',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True), nullable=False),
        sa.Column('application_id', UUID(as_uuid=True), nullable=False),
        sa.Column('action_type', sa.String(50), nullable=False),
        sa.Column('action_label', sa.String(255), nullable=False),
        sa.Column('field_name', sa.String(100), nullable=True),
        sa.Column('old_value', sa.Text(), nullable=True),
        sa.Column('new_value', sa.Text(), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('metadata', JSONB(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['applications.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_application_history_app_created', 'application_history', ['application_id', 'created_at'], unique=False)
    op.create_index('ix_application_history_user_created', 'application_history', ['user_id', 'created_at'], unique=False)
    op.create_index('ix_application_history_application', 'application_history', ['application_id'], unique=False)
    op.create_index('ix_application_history_user', 'application_history', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('application_history')
    op.drop_table('application_checklist')
    op.drop_table('application_reminders')
    op.drop_table('contacts')
    op.drop_table('company_research')