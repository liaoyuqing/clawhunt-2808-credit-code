"""Create the companies table."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_create_companies"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("uscc", sa.String(length=18), nullable=False),
        sa.Column("industry_code", sa.String(length=4), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("lifecycle_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lifecycle_reason", sa.String(length=200), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_companies_status", "companies", ["status"], unique=False)
    op.create_index("ix_companies_uscc", "companies", ["uscc"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_companies_uscc", table_name="companies")
    op.drop_index("ix_companies_status", table_name="companies")
    op.drop_table("companies")
