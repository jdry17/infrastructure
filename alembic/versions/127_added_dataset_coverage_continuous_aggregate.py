"""added dataset coverage continuous aggregate

Revision ID: 127
Revises: 126
Create Date: 2026-09-28 11:55:15.206223

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '127'
down_revision = '126'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Each key's covered time, for the coverage panel on /admin/dataset/:id.
    # Computing coverage straight from dataset_spans means merging every key's
    # overlapping spans first (loaders rewrite the last ~8 days daily), which took
    # ~7s for ciq/prices and would be far longer for ciq/financials/collections.
    #
    # A continuous aggregate can only bucket on the hypertable's time dimension,
    # creation_time, which says nothing about the period a span covers. It doesn't
    # need to: the bucket only groups spans for storage, and range_agg's union
    # within it is exact, holes included. Readers merge a key's buckets again with
    # range_agg(ranges) -- a span loaded late (a backfill, say) sits in the bucket
    # it was loaded in but still fills the period it covers.
    #
    # Weekly buckets: daily loaders get ~7 spans merged per row (ciq/prices goes
    # from 2.09M spans to 340k rows), while the unmaterialized tail read live from
    # dataset_spans stays at most ~2 weeks.
    #
    # greatest() because tsrange() raises on start > end, and one such span would
    # fail every refresh. Zero-length spans become empty ranges and drop out,
    # which is what get_coverage makes of them too.
    op.execute("""
        CREATE MATERIALIZED VIEW dataset_coverage
        WITH (timescaledb.continuous, timescaledb.materialized_only = false) AS
        SELECT
            time_bucket('7 days', creation_time) AS bucket,
            dataset_id,
            key,
            range_agg(tsrange(start_time, greatest(start_time, end_time))) AS ranges
        FROM dataset_spans
        GROUP BY bucket, dataset_id, key
        WITH NO DATA;
    """)
    # materialized_only = false (above) serves the tail live, so new spans show up
    # immediately; what the policy leaves stale is only deleted spans
    # (delete_dataset_spans) in buckets already materialized, until its next run.
    # start_offset NULL so those deletes are picked up however old the bucket --
    # a refresh only recomputes invalidated buckets, so the whole range is cheap.
    # end_offset of one bucket leaves the one still filling to the live query.
    op.execute("""
        SELECT add_continuous_aggregate_policy('dataset_coverage',
            start_offset => NULL,
            end_offset => INTERVAL '7 days',
            schedule_interval => INTERVAL '10 minutes');
    """)
    # As in migration 73, the backfill can't run here: refresh_continuous_aggregate
    # commits per chunk, which alembic's wrapping transaction doesn't allow. Until
    # it's run the view is correct but slow, computing everything live. See
    # ad_hoc/10_backfill_dataset_coverage.md.


def downgrade() -> None:
    op.execute("""
        SELECT remove_continuous_aggregate_policy('dataset_coverage',
                                                    if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS dataset_coverage;")
