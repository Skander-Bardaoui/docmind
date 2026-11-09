"""Initial baseline (no tables yet).

Revision ID: 0001
Revises:
Create Date: 2026-11-08 20:30:00
"""

from collections.abc import Sequence

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """No schema at this stage."""


def downgrade() -> None:
    """Nothing to revert."""
