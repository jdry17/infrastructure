"""fixed reddit sentiment mat view

Revision ID: 117
Revises: 116
Create Date: 2026-09-03 14:55:57.387710

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '117'
down_revision = '116'
branch_labels = None
depends_on = None

# Same view migration 114 created, with topic_terms' derivation swapped from
# topics.name UNION ALIAS to REDDIT_TERM alone -- REDDIT_TERM is now what every
# reddit loader matches against (a topic's own name is a REDDIT_TERM in its own
# right, written by brand/mappings alongside its aliases), and ALIAS is kept
# only for backwards compatibility, no longer read here or anywhere else in the
# reddit pipeline.
#
# A materialized view's query can't be altered in place, so it is dropped and
# recreated -- same name, same columns, same index, so nothing reading it (the
# website's social_media report, the bsnt signal) needs to change. Recreating
# drops the data along with the view, same as migration 114's own first
# creation: it comes back WITH NO DATA and needs a fresh
# REFRESH MATERIALIZED VIEW, see ../ad_hoc/6_refresh_reddit_sentiment_aggregate.md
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
        SUM(s.sentiment) FILTER (WHERE s.sentiment > 0) AS positive,
        SUM(s.sentiment) FILTER (WHERE s.sentiment < 0) AS negative
    FROM azalea.reddit_sentiment s
    JOIN topic_terms tt ON tt.subreddit = s.subreddit AND tt.keyword = s.keyword
    WHERE tt.keyword <> ''
    GROUP BY tt.topic_id, date_trunc('day', s.created_utc)
    WITH NO DATA;
"""

_OLD = """
    CREATE MATERIALIZED VIEW azalea.reddit_sentiment_aggregate AS
    WITH aliases AS (
        SELECT from_value AS topic_id, to_value AS term
        FROM mappings
        WHERE from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type = 'ALIAS'
    ), subreddits AS (
        SELECT from_value AS topic_id, to_value AS subreddit
        FROM mappings
        WHERE from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type = 'SUBREDDIT'
    ), terms AS (
        SELECT CAST(id AS TEXT) AS topic_id, name AS term FROM topics
        UNION
        SELECT topic_id, term FROM aliases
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
