"""add linkup soc aggregate

Revision ID: 101
Revises: 100
Create Date: 2026-08-22 15:07:51.345367

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '101'
down_revision = '100'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Daily buckets: linkup_soc's thrudate is already daily-granularity (one
    # row per company/soc_code per day), unlike dataset_spans_aggregate's
    # hourly buckets (migration 73), which exist to bound sub-daily boundary
    # loss for a table with genuinely continuous creation_time values.
    #
    # code mirrors employment.js's soc_counts query: minor-level SOC code
    # derived from the detail-level soc_code column. SUM(count) is an
    # ordinary combinable aggregate (unlike dataset_spans_aggregate's
    # key_hll, no distinct-counting concern here), so it rolls up correctly
    # across buckets with no special sketch type needed.
    op.execute("""
        CREATE MATERIALIZED VIEW azalea.linkup_soc_aggregate
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', thrudate) AS bucket,
            company_id,
            CASE WHEN SUBSTRING(soc_code, 1, 5) IN ('15-12', '31-11', '51-51')
                 THEN SUBSTRING(soc_code, 1, 5) || '00'
                 ELSE SUBSTRING(soc_code, 1, 4) || '000' END AS code,
            SUM(count) AS count
        FROM azalea.linkup_soc
        GROUP BY bucket, company_id, code
        WITH NO DATA;
    """)

    # Refresh daily, leaving the current (still-filling) day to real-time
    # aggregation and refreshing a few days back each time as a safety
    # margin -- same shape as dataset_spans_aggregate's policy, scaled from
    # hours to days to match this aggregate's daily buckets.
    op.execute("""
        SELECT add_continuous_aggregate_policy('azalea.linkup_soc_aggregate',
            start_offset => INTERVAL '3 days',
            end_offset => INTERVAL '1 day',
            schedule_interval => INTERVAL '1 day');
    """)

    # WITH NO DATA above means this view is empty until refreshed. As with
    # dataset_spans_aggregate (migration 73), the initial full-history
    # backfill can't go in this migration: refresh_continuous_aggregate does
    # its own internal commits per chunk, which isn't compatible with
    # running inside alembic's wrapping transaction. Run it manually,
    # outside alembic, per
    # ../auxiliary/101_add_linkup_soc_aggregate/backfill.md.
    # The policy above takes over incremental refreshes from then on.


def downgrade() -> None:
    op.execute("""
        SELECT remove_continuous_aggregate_policy('azalea.linkup_soc_aggregate',
                                                    if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.linkup_soc_aggregate;")