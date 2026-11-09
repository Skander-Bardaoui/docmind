"""Full-text search vectors for French and English chunks.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-08 22:55:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chunks",
        sa.Column(
            "content_tsv_fr",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('french', coalesce(content, ''))", persisted=True),
            nullable=True,
        ),
    )
    op.add_column(
        "chunks",
        sa.Column(
            "content_tsv_en",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english', coalesce(content, ''))", persisted=True),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_chunks_content_tsv_fr",
        "chunks",
        ["content_tsv_fr"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_index(
        "ix_chunks_content_tsv_en",
        "chunks",
        ["content_tsv_en"],
        unique=False,
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_chunks_content_tsv_en", table_name="chunks")
    op.drop_index("ix_chunks_content_tsv_fr", table_name="chunks")
    op.drop_column("chunks", "content_tsv_en")
    op.drop_column("chunks", "content_tsv_fr")
