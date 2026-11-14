"""Expand jobs.url to TEXT for long external job URLs."""

from alembic import op
import sqlalchemy as sa

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "jobs",
        "url",
        existing_type=sa.String(length=500),
        type_=sa.Text(),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM jobs WHERE length(url) > 500
            ) THEN
                RAISE EXCEPTION
                    'Cannot downgrade: jobs.url contains values longer than 500 characters';
            END IF;
        END
        $$;
    """)

    op.alter_column(
        "jobs",
        "url",
        existing_type=sa.Text(),
        type_=sa.String(length=500),
        existing_nullable=False,
    )