"""converted azalea prices and splits back to regular table

Revision ID: 52
Revises: 51
Create Date: 2026-05-28 10:00:51.759832

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '52'
down_revision = '51'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Commented out: ciq_prices, ciq_splits and ciq_adj_prices were never created
    # in migrations 44/45/46, so there is nothing to drop here on a clean replay.
    # op.execute("DROP VIEW azalea.ciq_adj_prices")
    # op.drop_table('ciq_prices', schema='azalea')
    # op.drop_table('ciq_splits', schema='azalea')
    pass


def downgrade() -> None:
    # Commented out: downgrade would re-create these as hypertables using
    # TigerData-specific tsdb.* syntax; superseded by plain-table versions in 53.
    # op.execute("""
    #     CREATE TABLE azalea.ciq_prices (
    #         time                 TIMESTAMPTZ      NOT NULL,
    #         ciq_trading_item_id  INTEGER          NOT NULL,
    #         open                 DOUBLE PRECISION,
    #         high                 DOUBLE PRECISION,
    #         low                  DOUBLE PRECISION,
    #         close                DOUBLE PRECISION,
    #         mid                  DOUBLE PRECISION,
    #         bid                  DOUBLE PRECISION,
    #         ask                  DOUBLE PRECISION,
    #         volume               DOUBLE PRECISION,
    #         vwap                 DOUBLE PRECISION,
    #         CONSTRAINT pk_ciq_prices PRIMARY KEY (time, ciq_trading_item_id)
    #     ) WITH (
    #         tsdb.hypertable,
    #         tsdb.orderby    = 'time DESC',
    #         tsdb.chunk_interval = '1 month'
    #     );
    # """)
    # op.execute("""
    #     CREATE TABLE azalea.ciq_splits (
    #         split_time           TIMESTAMPTZ      NOT NULL,
    #         ciq_trading_item_id  INTEGER          NOT NULL,
    #         split_factor         DOUBLE PRECISION NOT NULL,
    #         next_split_time      TIMESTAMPTZ      NOT NULL,
    #         CONSTRAINT pk_ciq_splits PRIMARY KEY (split_time, ciq_trading_item_id)
    #     ) WITH (
    #         tsdb.hypertable,
    #         tsdb.orderby    = 'time DESC',
    #         tsdb.chunk_interval = '1 month'
    #     );
    # """)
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