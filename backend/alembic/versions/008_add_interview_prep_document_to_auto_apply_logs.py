"""Add interview_prep_document_id to auto_apply_logs.

Revision ID: 008
Revises: 007
Create Date: 2026-11-11

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '008'
down_revision = '007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add interview_prep_document_id column to auto_apply_logs
    op.add_column(
        'auto_apply_logs',
        sa.Column(
            'interview_prep_document_id',
            postgresql.UUID(as_uuid=True),
            nullable=True
        )
    )

    # Add foreign key constraint
    op.create_foreign_key(
        'fk_auto_apply_logs_interview_prep_document_id',
        'auto_apply_logs',
        'generated_documents',
        ['interview_prep_document_id'],
        ['id'],
        ondelete='SET NULL'
    )

    # Add index on interview_prep_document_id
    op.create_index(
        'ix_auto_apply_logs_interview_prep_document',
        'auto_apply_logs',
        ['interview_prep_document_id']
    )


def downgrade() -> None:
    # Drop index first (must be dropped before column)
    op.drop_index(
        'ix_auto_apply_logs_interview_prep_document',
        table_name='auto_apply_logs'
    )

    # Drop foreign key constraint
    op.drop_constraint(
        'fk_auto_apply_logs_interview_prep_document_id',
        'auto_apply_logs',
        type_='foreignkey'
    )

    # Drop column
    op.drop_column('auto_apply_logs', 'interview_prep_document_id')