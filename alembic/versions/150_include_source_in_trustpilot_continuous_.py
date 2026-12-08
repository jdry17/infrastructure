"""include source in trustpilot continuous aggregate

Revision ID: 150
Revises: 149
Create Date: 2026-10-24 15:21:53.402691

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '150'
down_revision = '149'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # As trustpilot_reviews_aggregate (144), but one row per (business unit, day,
    # source): how the reviewer came to write the review, e.g. Organic, BasicLink,
    # AFSv2. Grouping by the raw source rather than a bucket of it (organic / invited)
    # lets the website change which sources go in which bucket at query time,
    # without rebuilding this.
    #
    # Alongside 144's rather than replacing it, so its readers keep working until
    # they move to this one, after which 144's can be dropped and this renamed
    op.execute("""
        CREATE MATERIALIZED VIEW azalea.trustpilot_reviews_aggregate_v2
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', published_date_time) AS time,
            business_unit,
            source,
            COALESCE(SUM(rating), 0) AS rating_sum,
            COUNT(rating) AS rating_count
        FROM azalea.trustpilot_reviews
        GROUP BY 1, business_unit, source
        WITH NO DATA;
    """)

    # so reviews loaded since the last refresh are visible straight away
    op.execute("""
        ALTER MATERIALIZED VIEW azalea.trustpilot_reviews_aggregate_v2
        SET (timescaledb.materialized_only = false);
    """)

    # as 144's: older periods loaded later need refreshing by hand, see
    # ../ad_hoc/15_backfill_trustpilot_reviews_aggregate.md
    op.execute("""
        SELECT add_continuous_aggregate_policy('azalea.trustpilot_reviews_aggregate_v2',
            start_offset => INTERVAL '30 days',
            end_offset => INTERVAL '1 day',
            schedule_interval => INTERVAL '1 day');
    """)

    # the initial backfill can't run inside alembic's transaction: as
    # ../ad_hoc/15_backfill_trustpilot_reviews_aggregate.md, with this view's name


def downgrade() -> None:
    op.execute("""
        SELECT remove_continuous_aggregate_policy('azalea.trustpilot_reviews_aggregate_v2',
                                                  if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.trustpilot_reviews_aggregate_v2;")
