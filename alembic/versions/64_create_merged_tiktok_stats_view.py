"""create merged tiktok stats view

Revision ID: 64
Revises: 63
Create Date: 2026-07-06 08:31:03.288531

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '64'
down_revision = '63'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # azalea.tiktok_stats (internal) is sampled at arbitrary times, so it's
    # first resampled to 1D using closed=right/label=right semantics (a
    # bucket labelled 2025-01-02 00:00:00 covers (2025-01-01 00:00:00,
    # 2025-01-02 00:00:00], and takes the last observation in that window) -
    # this makes its bucket labels line up with azalea.social_blade_tiktok's
    # dates, which already represent "stats known as of this exact instant".
    # heart_count is used for "likes" (heart/heart_count are identical -
    # heart_count matches the _count naming used for the other fields).
    # Where both sources have a row for the same (time, user_id), INTERNAL
    # wins over SOCIAL_BLADE.
    op.execute("""
        CREATE VIEW tiktok_stats AS
        WITH internal_resampled AS (
            SELECT
                time_bucket('1 day', time - INTERVAL '1 microsecond') + INTERVAL '1 day' AS time,
                user_id,
                last(follower_count, time) AS followers,
                last(following_count, time) AS following,
                last(heart_count, time) AS likes,
                last(video_count, time) AS videos
            FROM azalea.tiktok_stats
            GROUP BY 1, 2
        ),
        unioned AS (
            SELECT time, user_id, followers, following, likes, videos, 'INTERNAL' AS source, 0 AS source_priority
            FROM internal_resampled
            UNION ALL
            SELECT time, user_id, followers, following, likes, videos, 'SOCIAL_BLADE' AS source, 1 AS source_priority
            FROM azalea.social_blade_tiktok
        )
        SELECT DISTINCT ON (time, user_id)
            time, user_id, followers, following, likes, videos, source
        FROM unioned
        ORDER BY time, user_id, source_priority;
    """)


def downgrade() -> None:
    op.execute("DROP VIEW tiktok_stats;")
