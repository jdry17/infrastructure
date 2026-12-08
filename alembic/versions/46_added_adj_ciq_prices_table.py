"""added adj ciq prices table

Revision ID: 46
Revises: 45
Create Date: 2026-05-24 21:06:13.002580

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '46'
down_revision = '45'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Commented out: this view depends on ciq_prices and ciq_splits which are not
    # created until migration 53. The view is created there instead (via migration 54).
    # op.execute("""
    #     CREATE VIEW azalea.ciq_adj_prices AS
    #     WITH raw_cum AS (
    #         SELECT
    #             ciq_trading_item_id,
    #             split_time,
    #             EXP(SUM(LN(NULLIF(split_factor, 0))) OVER (
    #                 PARTITION BY ciq_trading_item_id
    #                 ORDER BY split_time DESC
    #                 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    #             )) AS cum_factor
    #         FROM azalea.ciq_splits
    #     ),
    #     intervals AS (
    #         SELECT
    #             ciq_trading_item_id,
    #             split_time,
    #             LEAD(split_time) OVER (PARTITION BY ciq_trading_item_id ORDER BY split_time) AS next_split_time,
    #             COALESCE(
    #                 LEAD(cum_factor) OVER (PARTITION BY ciq_trading_item_id ORDER BY split_time),
    #                 1.0
    #             ) AS factor
    #         FROM raw_cum
    #         UNION ALL
    #         SELECT
    #             ciq_trading_item_id,
    #             '-infinity'::timestamptz AS split_time,
    #             MIN(split_time)          AS next_split_time,
    #             MAX(cum_factor)          AS factor
    #         FROM raw_cum
    #         GROUP BY ciq_trading_item_id
    #     )
    #     SELECT
    #         p.time,
    #         p.ciq_trading_item_id,
    #         p.open   / COALESCE(i.factor, 1.0) AS open,
    #         p.high   / COALESCE(i.factor, 1.0) AS high,
    #         p.low    / COALESCE(i.factor, 1.0) AS low,
    #         p.close  / COALESCE(i.factor, 1.0) AS close,
    #         p.mid    / COALESCE(i.factor, 1.0) AS mid,
    #         p.bid    / COALESCE(i.factor, 1.0) AS bid,
    #         p.ask    / COALESCE(i.factor, 1.0) AS ask,
    #         p.volume * COALESCE(i.factor, 1.0) AS volume,
    #         p.vwap   / COALESCE(i.factor, 1.0) AS vwap
    #     FROM azalea.ciq_prices p
    #     LEFT JOIN intervals i ON
    #         i.ciq_trading_item_id = p.ciq_trading_item_id
    #         AND p.time >= i.split_time
    #         AND (i.next_split_time IS NULL OR p.time < i.next_split_time)
    # """)
    pass


def downgrade() -> None:
    # Commented out: view was never created in upgrade, nothing to drop.
    # op.execute("DROP VIEW azalea.ciq_adj_prices")
    pass
