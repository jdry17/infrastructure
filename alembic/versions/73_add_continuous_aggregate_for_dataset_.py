"""add continuous aggregate for dataset stats

Revision ID: 73
Revises: 72
Create Date: 2026-07-24 18:50:28.053597

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '73'
down_revision = '72'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Hourly buckets. Bucket >= boundary comparisons only match whole buckets,
    # so a query like "bucket >= NOW() - INTERVAL '24 hours'" always drops the
    # entire boundary bucket if its start is before the cutoff - even the part
    # of it that's genuinely within the window. With daily buckets that meant
    # losing up to ~24h of real data (e.g. querying at 00:05 would drop nearly
    # all of yesterday, collapsing "last 24h" down to "since midnight"). Hourly
    # shrinks that worst case to ~1h, which is an acceptable margin for an
    # admin stats page. The row-count cost of hourly vs daily buckets is small
    # in absolute terms either way (low hundreds of thousands to a couple
    # million rows total, trivial next to the 27M-row raw table), so it wasn't
    # worth trading correctness for.
    #
    # dataset_id is in the GROUP BY since stats are needed per dataset, not
    # globally.
    #
    # key_hll uses Timescale Toolkit's approx_count_distinct - plain
    # COUNT(DISTINCT key) can't be used in a continuous aggregate here because
    # even where DISTINCT aggregates are allowed, per-bucket distinct counts
    # can't be correctly summed across buckets for a rolling 1d/7d window (a
    # key active in multiple buckets would be double-counted). HLL sketches are
    # specifically designed to roll up correctly via rollup()/distinct_count().
    # SUM(row_count)/MAX(creation_time) don't have this problem - they're
    # ordinary combinable aggregates.
    op.execute("""
        CREATE MATERIALIZED VIEW dataset_spans_aggregate
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 hour', creation_time) AS bucket,
            dataset_id,
            SUM(row_count) AS row_count,
            MAX(creation_time) AS last_updated,
            approx_count_distinct(key) AS key_hll
        FROM dataset_spans
        GROUP BY bucket, dataset_id
        WITH NO DATA;
    """)

    # Refresh every hour, leaving the current (still-filling) hour to real-time
    # aggregation and refreshing a few hours back each time as a safety margin.
    op.execute("""
        SELECT add_continuous_aggregate_policy('dataset_spans_aggregate',
            start_offset => INTERVAL '3 hours',
            end_offset => INTERVAL '1 hour',
            schedule_interval => INTERVAL '1 hour');
    """)

    # WITH NO DATA above means this view is empty until refreshed. The initial
    # full-history backfill can't go in this migration: refresh_continuous_aggregate
    # does its own internal commits per chunk as it processes, which isn't
    # compatible with running inside alembic's single wrapping transaction.
    # Run this manually, outside alembic, after upgrading:
    #   CALL refresh_continuous_aggregate('dataset_spans_aggregate', NULL, NULL);
    # NULL, NULL means the full range - covers the ~215 days of existing history.
    # The policy above takes over incremental refreshes from then on.


def downgrade() -> None:
    op.execute("""
        SELECT remove_continuous_aggregate_policy('dataset_spans_aggregate',
                                                    if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS dataset_spans_aggregate;")
