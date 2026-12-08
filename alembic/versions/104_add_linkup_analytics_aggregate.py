"""add linkup analytics aggregate

Revision ID: 104
Revises: 103
Create Date: 2026-08-23 16:11:27.291652

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '104'
down_revision = '103'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Requires azalea.linkup_analytics to already be a hypertable -- see
    # ../ad_hoc/4_convert_linkup_analytics_to_hypertable.md. Run that
    # conversion manually before applying this migration; nothing in the
    # revision chain enforces the ordering.
    #
    # Monthly buckets, not daily like linkup_soc_aggregate: this feeds
    # employment.js's company-selection query (a company is shown for a
    # stock if it was ever >1% of that stock's aggregate jobs in some
    # month), which needs "was this company ever significant" over
    # meaningful stretches of time, not single-day noise. AVG (not SUM) of
    # jobsactive, since jobsactive is a daily level/snapshot, not a flow --
    # summing it across a month would overcount the same active postings
    # once per day they stayed open, rather than giving a representative
    # activity level for that month.
    op.execute("""
        CREATE MATERIALIZED VIEW azalea.linkup_analytics_aggregate
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 month', jobsdate) AS bucket,
            blevel AS company_id,
            AVG(jobsactive) AS avg_jobs
        FROM azalea.linkup_analytics
        GROUP BY bucket, company_id
        WITH NO DATA;
    """)

    # materialized_only defaults to true (confirmed against
    # azalea.linkup_soc_aggregate's live setting -- migration 101 never set
    # this, and it's true there too, contrary to what its own comments
    # assumed). Left at the default, this view would only ever return fully
    # materialized months, so a brand-new company's first day of data
    # wouldn't appear until the next scheduled refresh runs -- exactly the
    # multi-day lag employment.js's company-selection query can't tolerate
    # (see migration 77 for the same fix applied to dataset_spans_aggregate).
    # Setting this to false unions in a live query over the current,
    # not-yet-materialized month, so new data is visible immediately.
    op.execute("""
        ALTER MATERIALIZED VIEW azalea.linkup_analytics_aggregate
        SET (timescaledb.materialized_only = false);
    """)

    # Refresh daily even though buckets are monthly: incremental refresh
    # cost scales with the size of the refreshed window, not the bucket
    # width, so a daily cadence stays cheap while keeping the last couple of
    # months current. The still-filling current month is left to real-time
    # aggregation (see employment.js's reliance on this: a brand-new
    # company's first day of data must be visible immediately, not after a
    # month completes or a refresh runs).
    #
    # start_offset - end_offset must span at least 2 bucket widths (confirmed
    # the hard way: "policy refresh window too small" from a 2mo/1mo pair,
    # which only covers 1 monthly bucket) -- 3mo/1mo gives a 2-month window.
    op.execute("""
        SELECT add_continuous_aggregate_policy('azalea.linkup_analytics_aggregate',
            start_offset => INTERVAL '3 months',
            end_offset => INTERVAL '1 month',
            schedule_interval => INTERVAL '1 day');
    """)

    # WITH NO DATA above means this view is empty until refreshed. As with
    # linkup_soc_aggregate (migration 101), the initial full-history
    # backfill can't go in this migration: refresh_continuous_aggregate does
    # its own internal commits per chunk, which isn't compatible with
    # running inside alembic's wrapping transaction. Run it manually,
    # outside alembic, per
    # ../ad_hoc/5_add_linkup_analytics_aggregate_backfill.md.
    # The policy above takes over incremental refreshes from then on.


def downgrade() -> None:
    op.execute("""
        SELECT remove_continuous_aggregate_policy('azalea.linkup_analytics_aggregate',
                                                    if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.linkup_analytics_aggregate;")
