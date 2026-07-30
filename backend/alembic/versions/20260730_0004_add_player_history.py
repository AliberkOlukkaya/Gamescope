"""add Steam player count history

Revision ID: 20260730_0004
Revises: 20260730_0003
Create Date: 2026-07-30
"""

import sqlalchemy as sa
from alembic import op

revision = "20260730_0004"
down_revision = "20260730_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("games", sa.Column("latest_player_count", sa.BigInteger(), nullable=True))
    op.add_column(
        "games", sa.Column("player_count_updated_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_table(
        "game_player_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("player_count", sa.BigInteger(), nullable=False),
        sa.Column(
            "collected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("player_count >= 0", name="ck_game_player_history_nonnegative"),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_game_player_history_game_id_collected_at",
        "game_player_history",
        ["game_id", "collected_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_game_player_history_game_id_collected_at", table_name="game_player_history"
    )
    op.drop_table("game_player_history")
    op.drop_column("games", "player_count_updated_at")
    op.drop_column("games", "latest_player_count")
