"""add Steam price history

Revision ID: 20260730_0003
Revises: 20260730_0002
Create Date: 2026-07-30
"""

import sqlalchemy as sa
from alembic import op

revision = "20260730_0003"
down_revision = "20260730_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "game_price_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("current_price", sa.BigInteger(), nullable=True),
        sa.Column("original_price", sa.BigInteger(), nullable=True),
        sa.Column("discount_percent", sa.Integer(), server_default="0", nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=True),
        sa.Column("is_free", sa.Boolean(), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_game_price_history_game_id_collected_at",
        "game_price_history",
        ["game_id", "collected_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_game_price_history_game_id_collected_at",
        table_name="game_price_history",
    )
    op.drop_table("game_price_history")
