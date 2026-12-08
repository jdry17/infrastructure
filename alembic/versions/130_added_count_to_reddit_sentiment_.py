"""added count to reddit_sentiment_aggregate

Revision ID: 130
Revises: 129
Create Date: 2026-09-29 18:49:19.029576

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '130'
down_revision = '129'
branch_labels = None
depends_on = None

# 119's view plus a `count` column -- the number of scored mentions in each
# (topic_id, day). positive/negative are sums, so without a count there's no way
# back to a per-mention average sentiment, nor a mention volume to plot (see
# scratch/TECH-538-ibis-paint/Untitled.ipynb). With a per-day (sum, count) pair a
# trailing mean over any window is just rolling_sum / rolling_count.
#
# Dropped and recreated WITH NO DATA as 119 was, so it needs a fresh REFRESH
# MATERIALIZED VIEW afterwards, see ../ad_hoc/6_refresh_reddit_sentiment_aggregate.md
_TOPIC_TERMS = """
    WITH subreddits AS (
        SELECT from_value AS topic_id, to_value AS subreddit
        FROM mappings
        WHERE from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type = 'SUBREDDIT'
    ), terms AS (
        SELECT from_value AS topic_id, to_value AS term
        FROM mappings
        WHERE from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type = 'REDDIT_TERM'
    ), topic_terms AS (
        SELECT DISTINCT subreddits.topic_id, LOWER(subreddits.subreddit) AS subreddit,
               TRIM(REGEXP_REPLACE(REGEXP_REPLACE(UNACCENT(LOWER(terms.term)),
                                   '[^a-z0-9\\s]', '', 'g'), '\\s+', ' ', 'g')) AS keyword
        FROM subreddits
        JOIN terms ON subreddits.topic_id = terms.topic_id
    )
"""

_NEW = f"""
    CREATE MATERIALIZED VIEW azalea.reddit_sentiment_aggregate AS
    {_TOPIC_TERMS}
    SELECT
        tt.topic_id,
        date_trunc('day', s.created_utc) AS time,
        COALESCE(SUM(s.sentiment) FILTER (WHERE s.sentiment > 0), 0) AS positive,
        COALESCE(SUM(s.sentiment) FILTER (WHERE s.sentiment < 0), 0) AS negative,
        COUNT(*) AS count
    FROM azalea.reddit_sentiment s
    JOIN topic_terms tt ON tt.subreddit = s.subreddit AND tt.keyword = s.keyword
    WHERE tt.keyword <> ''
    GROUP BY tt.topic_id, date_trunc('day', s.created_utc)
    WITH NO DATA;
"""

# 119's own view, unchanged -- what downgrade() restores
_OLD = f"""
    CREATE MATERIALIZED VIEW azalea.reddit_sentiment_aggregate AS
    {_TOPIC_TERMS}
    SELECT
        tt.topic_id,
        date_trunc('day', s.created_utc) AS time,
        COALESCE(SUM(s.sentiment) FILTER (WHERE s.sentiment > 0), 0) AS positive,
        COALESCE(SUM(s.sentiment) FILTER (WHERE s.sentiment < 0), 0) AS negative
    FROM azalea.reddit_sentiment s
    JOIN topic_terms tt ON tt.subreddit = s.subreddit AND tt.keyword = s.keyword
    WHERE tt.keyword <> ''
    GROUP BY tt.topic_id, date_trunc('day', s.created_utc)
    WITH NO DATA;
"""

_INDEX = """
    CREATE UNIQUE INDEX ix_reddit_sentiment_aggregate_topic_id_time_covering
        ON azalea.reddit_sentiment_aggregate (topic_id, time)
        INCLUDE ({columns});
"""


def _replace(create_sql: str, columns: str) -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.reddit_sentiment_aggregate;")
    op.execute(create_sql)
    op.execute(_INDEX.format(columns=columns))


def upgrade() -> None:
    _replace(_NEW, "positive, negative, count")


def downgrade() -> None:
    _replace(_OLD, "positive, negative")
