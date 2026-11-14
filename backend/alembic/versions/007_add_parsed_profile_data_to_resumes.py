"""Add parsed_profile_data column to resumes table."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "resumes",
        sa.Column("parsed_profile_data", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("resumes", "parsed_profile_data")