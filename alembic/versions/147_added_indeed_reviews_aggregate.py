"""added indeed reviews aggregate

Revision ID: 147
Revises: 146
Create Date: 2026-10-23 07:21:00.864056

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '147'
down_revision = '146'
branch_labels = None
depends_on = None

# 1-5 star ratings, where 0 means the reviewer skipped the rating -- about 18% of
# each sub-rating, and a handful of overall ratings
_STAR_RATINGS = [
    "overall",
    "work_and_life_balance",
    "compensation_and_benefits",
    "job_security_and_advancement",
    "management",
    "culture_and_values",
]


def _columns() -> str:
    cols = []
    for name in _STAR_RATINGS:
        col = f"{name}_rating"
        cols += [f"COALESCE(SUM({col}) FILTER (WHERE {col} > 0), 0) AS {name}_sum",
                 f"COUNT(*) FILTER (WHERE {col} > 0) AS {name}_count"]
    return ",\n        ".join(cols)


def upgrade() -> None:
    # One row per (company, day) with a (sum, count) pair per rating, so the
    # website can show a trailing mean over any window (30D, 90D, 1Y) as
    # rolling_sum / rolling_count -- as with glassdoor_reviews_aggregate (138).
    #
    # Requires azalea.indeed_reviews to already be a hypertable -- see
    # ../ad_hoc/16_convert_indeed_reviews_to_hypertable.md. Nothing in the
    # revision chain enforces that ordering
    op.execute(f"""
        CREATE MATERIALIZED VIEW azalea.indeed_reviews_aggregate
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', submission_date) AS time,
            company_url,
            {_columns()}
        FROM azalea.indeed_reviews
        -- as the site shows them: a few reviews come back DISCARDED
        WHERE review_status = 'APPROVED'
        GROUP BY 1, company_url
        WITH NO DATA;
    """)

    # so reviews loaded since the last refresh are visible straight away
    op.execute("""
        ALTER MATERIALIZED VIEW azalea.indeed_reviews_aggregate
        SET (timescaledb.materialized_only = false);
    """)

    # The loader replaces a company's reviews a window at a time, so a re-run over
    # a period older than start_offset -- e.g. a company skipped for exceeding
    # max_total_reviews, loaded later -- isn't picked up by this policy: refresh that
    # period by hand, see ../ad_hoc/17_backfill_indeed_reviews_aggregate.md
    op.execute("""
        SELECT add_continuous_aggregate_policy('azalea.indeed_reviews_aggregate',
            start_offset => INTERVAL '30 days',
            end_offset => INTERVAL '1 day',
            schedule_interval => INTERVAL '1 day');
    """)

    # the initial backfill can't run inside alembic's transaction, see
    # ../ad_hoc/17_backfill_indeed_reviews_aggregate.md


def downgrade() -> None:
    # leaves indeed_reviews a hypertable, see
    # ../ad_hoc/16_convert_indeed_reviews_to_hypertable.md to revert that
    op.execute("""
        SELECT remove_continuous_aggregate_policy('azalea.indeed_reviews_aggregate',
                                                  if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.indeed_reviews_aggregate;")
