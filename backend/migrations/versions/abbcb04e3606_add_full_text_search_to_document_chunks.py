
"""add full text search to document chunks

Revision ID: abbcb04e3606
Revises: f6a9441c6303
"""
from sqlalchemy.dialects import postgresql
from alembic import op
import sqlalchemy as sa


revision = "abbcb04e3606"
down_revision = "f6a9441c6303"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "document_chunks",
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed(
                "to_tsvector('english', content)",
                persisted=True,
            ),
            nullable=True,
        ),
    )

    op.create_index(
        "ix_document_chunks_search_vector",
        "document_chunks",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_chunks_search_vector",
        table_name="document_chunks",
    )

    op.drop_column(
        "document_chunks",
        "search_vector",
    )
