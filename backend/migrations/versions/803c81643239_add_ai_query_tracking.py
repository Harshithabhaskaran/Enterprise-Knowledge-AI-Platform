
"""add ai query tracking

Revision ID: 803c81643239
Revises: f234c77bbe69
Create Date: 2026-12-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "803c81643239"
down_revision: Union[str, Sequence[str], None] = "f234c77bbe69"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create AI query tracking table."""

    op.create_table(
        "ai_queries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_ai_queries_tenant_created_at",
        "ai_queries",
        ["tenant_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    """Remove AI query tracking table."""

    op.drop_index(
        "ix_ai_queries_tenant_created_at",
        table_name="ai_queries",
    )
    op.drop_table("ai_queries")
