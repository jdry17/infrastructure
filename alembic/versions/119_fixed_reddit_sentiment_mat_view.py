"""fixed reddit sentiment mat view

Revision ID: 119
Revises: 118
Create Date: 2026-09-03 18:54:19.359237

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '119'
down_revision = '118'
branch_labels = None
depends_on = None

# Same view 117 left behind, with positive/negative each wrapped in
# COALESCE(..., 0). A (topic_id, day) group exists as soon as one scored
# mention does -- the FILTER clauses only null out when every mention in
# that group falls on the other side (e.g. a day that's all negative left
# positive NULL, not 0), which is what this fixes.
#
# A materialized view's query can't be altered in place, so it is dropped and
# recreated -- same name, same columns, same index, so nothing reading it (the
# website's social_media report, the bsnt signal) needs to change. Recreating
# drops the data along with the view, same as 117's own recreation: it comes
# back WITH NO DATA and needs a fresh REFRESH MATERIALIZED VIEW, see
# ../ad_hoc/6_refresh_reddit_sentiment_aggregate.md
_NEW = """
    CREATE MATERIALIZED VIEW azalea.reddit_sentiment_aggregate AS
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

# 117's own view, unchanged -- what downgrade() restores
_OLD = """
    CREATE MATERIALIZED VIEW azalea.reddit_sentiment_aggregate AS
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
    SELECT
        tt.topic_id,
        date_trunc('day', s.created_utc) AS time,
        SUM(s.sentiment) FILTER (WHERE s.sentiment > 0) AS positive,
        SUM(s.sentiment) FILTER (WHERE s.sentiment < 0) AS negative
    FROM azalea.reddit_sentiment s
    JOIN topic_terms tt ON tt.subreddit = s.subreddit AND tt.keyword = s.keyword
    WHERE tt.keyword <> ''
    GROUP BY tt.topic_id, date_trunc('day', s.created_utc)
    WITH NO DATA;
"""

_INDEX = """
    CREATE UNIQUE INDEX ix_reddit_sentiment_aggregate_topic_id_time_covering
        ON azalea.reddit_sentiment_aggregate (topic_id, time)
        INCLUDE (positive, negative);
"""


def _replace(create_sql: str) -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.reddit_sentiment_aggregate;")
    op.execute(create_sql)
    op.execute(_INDEX)


def upgrade() -> None:
    _replace(_NEW)


def downgrade() -> None:
    _replace(_OLD)
