"""fixed instagram_stats view

Revision ID: 76
Revises: 75
Create Date: 2026-07-25 08:28:52.264821

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '76'
down_revision = '75'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # azalea.instagram_stats (internal) is sampled at arbitrary times, so it's
    # first resampled to 1D using closed=right/label=right semantics (a
    # bucket labelled 2025-01-02 00:00:00 covers (2025-01-01 00:00:00,
    # 2025-01-02 00:00:00], and takes the last observation in that window) -
    # this makes its bucket labels line up with azalea.social_blade_instagram's
    # dates, which already represent "stats known as of this exact instant".
    # The internal loader only started collecting follows_count/media_count
    # recently (historical rows were backfilled with followers_count only,
    # leaving follows_count/media_count NULL), so an internal day is only
    # used if ALL three fields are populated - otherwise SOCIAL_BLADE is
    # used for that day instead, since it always has complete data.
    op.execute("DROP VIEW instagram_stats;")
    op.execute("""
        CREATE VIEW instagram_stats AS
        WITH internal_resampled AS (
            SELECT
                time_bucket('1 day', time - INTERVAL '1 microsecond') + INTERVAL '1 day' AS time,
                username,
                last(followers_count, time) AS followers_count,
                last(follows_count, time) AS follows_count,
                last(media_count, time) AS media_count
            FROM azalea.instagram_stats
            GROUP BY 1, 2
        ),
        internal_complete AS (
            SELECT time, username, followers_count, follows_count, media_count
            FROM internal_resampled
            WHERE followers_count IS NOT NULL
              AND follows_count IS NOT NULL
              AND media_count IS NOT NULL
        ),
        unioned AS (
            SELECT time, username, followers_count, follows_count, media_count,
                   'INTERNAL' AS source, 0 AS source_priority
            FROM internal_complete
            UNION ALL
            SELECT time, username, followers AS followers_count,
                   following AS follows_count, media_count,
                   'SOCIAL_BLADE' AS source, 1 AS source_priority
            FROM azalea.social_blade_instagram
        )
        SELECT DISTINCT ON (time, username)
            time, username, followers_count, follows_count, media_count, source
        FROM unioned
        ORDER BY time, username, source_priority;
    """)


def downgrade() -> None:
    op.execute("DROP VIEW instagram_stats;")
    op.execute("""
        CREATE VIEW instagram_stats AS
        WITH internal_resampled AS (
            SELECT
                time_bucket('1 day', time - INTERVAL '1 microsecond') + INTERVAL '1 day' AS time,
                username,
                last(count, time) AS followers
            FROM azalea.instagram_followers
            GROUP BY 1, 2
        ),
        unioned AS (
            SELECT time, username, followers, 'INTERNAL' AS source, 0 AS source_priority
            FROM internal_resampled
            UNION ALL
            SELECT time, username, followers, 'SOCIAL_BLADE' AS source, 1 AS source_priority
            FROM azalea.social_blade_instagram
        )
        SELECT DISTINCT ON (time, username)
            time, username, followers, source
        FROM unioned
        ORDER BY time, username, source_priority;
    """)
