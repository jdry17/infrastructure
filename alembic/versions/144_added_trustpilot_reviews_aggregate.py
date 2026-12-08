"""added trustpilot reviews aggregate

Revision ID: 144
Revises: 143
Create Date: 2026-10-22 08:45:33.763226

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '144'
down_revision = '143'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # One row per (business unit, day) with the (sum, count) of its reviews' star
    # ratings, 1-5, so the website can show a trailing mean over any window (30D,
    # 90D, 1Y) as rolling_sum / rolling_count -- as with glassdoor_reviews_aggregate
    # (138).
    #
    # Requires azalea.trustpilot_reviews to already be a hypertable -- see
    # ../ad_hoc/14_convert_trustpilot_reviews_to_hypertable.md. Nothing in the
    # revision chain enforces that ordering
    op.execute("""
        CREATE MATERIALIZED VIEW azalea.trustpilot_reviews_aggregate
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', published_date_time) AS time,
            business_unit,
            COALESCE(SUM(rating), 0) AS rating_sum,
            COUNT(rating) AS rating_count
        FROM azalea.trustpilot_reviews
        GROUP BY 1, business_unit
        WITH NO DATA;
    """)

    # so reviews loaded since the last refresh are visible straight away
    op.execute("""
        ALTER MATERIALIZED VIEW azalea.trustpilot_reviews_aggregate
        SET (timescaledb.materialized_only = false);
    """)

    # The loader's regular runs only write the last few weeks, which this policy
    # covers. Anything loaded for an older period -- a backfill of a domain, or the
    # trustpilot/reviews_auth loader filling partitions' oldest reviews -- isn't picked
    # up by it: refresh that period by hand, see
    # ../ad_hoc/15_backfill_trustpilot_reviews_aggregate.md
    op.execute("""
        SELECT add_continuous_aggregate_policy('azalea.trustpilot_reviews_aggregate',
            start_offset => INTERVAL '30 days',
            end_offset => INTERVAL '1 day',
            schedule_interval => INTERVAL '1 day');
    """)

    # the initial backfill can't run inside alembic's transaction, see
    # ../ad_hoc/15_backfill_trustpilot_reviews_aggregate.md


def downgrade() -> None:
    # leaves trustpilot_reviews a hypertable, see
    # ../ad_hoc/14_convert_trustpilot_reviews_to_hypertable.md to revert that
    op.execute("""
        SELECT remove_continuous_aggregate_policy('azalea.trustpilot_reviews_aggregate',
                                                  if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.trustpilot_reviews_aggregate;")
