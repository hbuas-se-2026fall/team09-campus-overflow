"""add tags.kind (F21 tag classification)

Revision ID: 2b7c9d1e4f60
Revises: 78debaff54c7
Create Date: 2026-12-03
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "2b7c9d1e4f60"
down_revision: str | None = "78debaff54c7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tags",
        sa.Column(
            "kind",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'custom'"),
        ),
    )
    op.create_check_constraint(
        "ck_tags_kind",
        "tags",
        "kind IN ('course', 'tech', 'custom')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_tags_kind", "tags", type_="check")
    op.drop_column("tags", "kind")
