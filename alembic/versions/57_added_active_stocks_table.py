"""added active stocks table

Revision ID: 57
Revises: 56
Create Date: 2026-06-02 17:53:22.715184

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '57'
down_revision = '56'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE MATERIALIZED VIEW active_stocks_v2 AS
        SELECT s.id AS stock_id, TRUE AS active
        FROM stocks_v2 s
        WHERE EXISTS (
            SELECT 1
            FROM stock_mappings_v2 m
            WHERE m.stock_id = s.id
              AND m.type = 'BLOOMBERG_TICKER'
              AND m.end_time IS NULL
        )
        AND s.ciq_trading_item_id IS NOT NULL
        AND EXISTS (
            SELECT 1
            FROM azalea.ciq_adj_prices p
            WHERE p.ciq_trading_item_id = s.ciq_trading_item_id
              AND p.time >= NOW() - INTERVAL '30 days'
        )
    """)
    # Unique index required for REFRESH CONCURRENTLY (non-blocking refreshes)
    op.execute("CREATE UNIQUE INDEX ON active_stocks_v2 (stock_id)")
    # Partial index for fast active-only lookups
    op.execute("CREATE INDEX ON active_stocks_v2 (stock_id) WHERE active")


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW active_stocks_v2")
