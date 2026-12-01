
"""add password hash to users

Revision ID: f234c77bbe69
Revises: abbcb04e3606
Create Date: 2026-11-30 17:38:41.473800
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f234c77bbe69"
down_revision: Union[str, Sequence[str], None] = "abbcb04e3606"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add nullable password hash without affecting existing users."""
    op.add_column(
        "users",
        sa.Column(
            "password_hash",
            sa.String(length=255),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Remove the password hash column."""
    op.drop_column("users", "password_hash")
