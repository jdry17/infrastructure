"""create merged youtube stats view

Revision ID: 63
Revises: 62
Create Date: 2026-07-06 08:24:51.769338

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '63'
down_revision = '62'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # azalea.youtube_stats (internal) is sampled at arbitrary times, so it's
    # first resampled to 1D using closed=right/label=right semantics (a
    # bucket labelled 2025-01-02 00:00:00 covers (2025-01-01 00:00:00,
    # 2025-01-02 00:00:00], and takes the last observation in that window) -
    # this makes its bucket labels line up with azalea.social_blade_youtube's
    # dates, which already represent "stats known as of this exact instant".
    # Where both sources have a row for the same (time, channel_id), INTERNAL
    # wins over SOCIAL_BLADE.
    op.execute("""
        CREATE VIEW youtube_stats AS
        WITH internal_resampled AS (
            SELECT
                time_bucket('1 day', time - INTERVAL '1 microsecond') + INTERVAL '1 day' AS time,
                channel_id,
                last(subscriber_count, time) AS subscribers,
                last(view_count, time) AS views,
                last(video_count, time) AS videos
            FROM azalea.youtube_stats
            GROUP BY 1, 2
        ),
        unioned AS (
            SELECT time, channel_id, subscribers, views, videos, 'INTERNAL' AS source, 0 AS source_priority
            FROM internal_resampled
            UNION ALL
            SELECT time, channel_id, subscribers, views, videos, 'SOCIAL_BLADE' AS source, 1 AS source_priority
            FROM azalea.social_blade_youtube
        )
        SELECT DISTINCT ON (time, channel_id)
            time, channel_id, subscribers, views, videos, source
        FROM unioned
        ORDER BY time, channel_id, source_priority;
    """)


def downgrade() -> None:
    op.execute("DROP VIEW youtube_stats;")
