"""added glassdoor reviews aggregate

Revision ID: 138
Revises: 137
Create Date: 2026-10-15 09:24:35.932839

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '138'
down_revision = '137'
branch_labels = None
depends_on = None

# 1-5 star ratings, where 0 means the reviewer skipped the rating
_STAR_RATINGS = [
    "overall",
    "career_opportunities",
    "compensation_and_benefits",
    "culture_and_values",
    "diversity_and_inclusion",
    "senior_leadership",
    "work_life_balance",
]

# categorical ratings, scored -1/0/+1. Anything unlisted (NULL, and NO_OPINION for
# rating_ceo) is no data, so is in neither the sum nor the count. NEUTRAL is a real
# answer for business_outlook ("will stay the same"), so is scored 0 and counted
_SCORED_RATINGS = {
    "ceo": {"APPROVE": 1, "DISAPPROVE": -1},
    "business_outlook": {"POSITIVE": 1, "NEUTRAL": 0, "NEGATIVE": -1},
    "recommend_to_friend": {"POSITIVE": 1, "NEGATIVE": -1},
}


def _columns() -> str:
    cols = []
    for name in _STAR_RATINGS:
        col = f"rating_{name}"
        cols += [f"COALESCE(SUM({col}) FILTER (WHERE {col} > 0), 0) AS {name}_sum",
                 f"COUNT(*) FILTER (WHERE {col} > 0) AS {name}_count"]
    for name, scores in _SCORED_RATINGS.items():
        col = f"rating_{name}"
        whens = " ".join(f"WHEN '{k}' THEN {v}" for k, v in scores.items())
        values = ", ".join(f"'{k}'" for k in scores)
        cols += [f"COALESCE(SUM(CASE {col} {whens} END), 0) AS {name}_sum",
                 f"COUNT(*) FILTER (WHERE {col} IN ({values})) AS {name}_count"]
    return ",\n        ".join(cols)


def upgrade() -> None:
    # One row per (employer, day) with a (sum, count) pair per rating, so the
    # website can show a trailing mean over any window (30D, 90D, 1Y) as
    # rolling_sum / rolling_count -- as with reddit_sentiment_aggregate (130).
    #
    # Requires azalea.glassdoor_reviews to already be a hypertable -- see
    # ../ad_hoc/12_convert_glassdoor_reviews_to_hypertable.md. Nothing in the
    # revision chain enforces that ordering
    op.execute(f"""
        CREATE MATERIALIZED VIEW azalea.glassdoor_reviews_aggregate
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', review_date_time) AS time,
            employer_id,
            {_columns()}
        FROM azalea.glassdoor_reviews
        -- full- and part-time staff only: interns rate far higher (4.3 vs 3.6
        -- overall) and are a varying share. NULL is taken as full-time, since
        -- Glassdoor gave no status for nearly every review before 2012 and ~44%
        -- in 2015-16, so dropping those would gut that history
        WHERE COALESCE(employment_status, 'REGULAR') IN ('REGULAR', 'PART_TIME')
        GROUP BY 1, employer_id
        WITH NO DATA;
    """)

    # so reviews loaded since the last refresh are visible straight away
    op.execute("""
        ALTER MATERIALIZED VIEW azalea.glassdoor_reviews_aggregate
        SET (timescaledb.materialized_only = false);
    """)

    # The loader replaces an employer's reviews a window at a time, so a re-run
    # over a period older than start_offset isn't picked up by this policy: refresh
    # that period by hand, see ../ad_hoc/13_backfill_glassdoor_reviews_aggregate.md
    op.execute("""
        SELECT add_continuous_aggregate_policy('azalea.glassdoor_reviews_aggregate',
            start_offset => INTERVAL '30 days',
            end_offset => INTERVAL '1 day',
            schedule_interval => INTERVAL '1 day');
    """)

    # the initial backfill can't run inside alembic's transaction, see
    # ../ad_hoc/13_backfill_glassdoor_reviews_aggregate.md


def downgrade() -> None:
    # leaves glassdoor_reviews a hypertable, see
    # ../ad_hoc/12_convert_glassdoor_reviews_to_hypertable.md to revert that
    op.execute("""
        SELECT remove_continuous_aggregate_policy('azalea.glassdoor_reviews_aggregate',
                                                  if_exists => true);
    """)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.glassdoor_reviews_aggregate;")
