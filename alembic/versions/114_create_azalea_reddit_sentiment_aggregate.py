"""create azalea.reddit_sentiment_aggregate

Revision ID: 114
Revises: 113
Create Date: 2026-09-02 22:18:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '114'
down_revision = '113'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A plain materialized view, not a timescaledb.continuous aggregate like
    # linkup_analytics_aggregate/linkup_soc_aggregate -- azalea.reddit_sentiment
    # isn't a hypertable (confirmed against timescaledb_information.hypertables),
    # and topic_id isn't one of its own columns anyway: it only exists by
    # joining through mappings/topics, the same (subreddit, keyword) -> topic_id
    # derivation datasets/loaders/reddit/sentiment/main.py's own
    # _get_topic_terms uses, duplicated here since a view can't import that
    # loader's Python.
    op.execute("""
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
    """)

    # (topic_id, time) is the website's own filter order (by topic, then by
    # time range) -- UNIQUE rather than a plain index costs nothing extra
    # (topic_id/time is already a natural key of the GROUP BY above) and is
    # what REFRESH MATERIALIZED VIEW CONCURRENTLY requires later, so refreshes
    # don't have to block readers. positive/negative are
    # INCLUDEd, not keyed on, since they're payload only for this query shape
    # -- letting it be answered as an index-only scan
    op.execute("""
        CREATE UNIQUE INDEX ix_reddit_sentiment_aggregate_topic_id_time_covering
            ON azalea.reddit_sentiment_aggregate (topic_id, time)
            INCLUDE (positive, negative);
    """)

    # WITH NO DATA above means this view is empty until refreshed -- see
    # ../ad_hoc/6_refresh_reddit_sentiment_aggregate.md, not run here, same
    # reasoning as linkup_analytics_aggregate's own backfill (migration 104):
    # reddit_sentiment is about to grow by orders of magnitude (see the
    # reddit/sentiment loader's pending large run), so how long a first
    # refresh takes isn't yet known, and shouldn't run inside alembic's
    # wrapping transaction regardless.


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.reddit_sentiment_aggregate;")
