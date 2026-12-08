"""create merged instagram stats view

Revision ID: 62
Revises: 61
Create Date: 2026-07-05 12:40:39.311101

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '62'
down_revision = '61'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # azalea.instagram_followers is sampled at arbitrary times, so it's first
    # resampled to 1D using closed=right/label=right semantics (a bucket
    # labelled 2025-01-02 00:00:00 covers (2025-01-01 00:00:00, 2025-01-02
    # 00:00:00], and takes the last observation in that window) - this makes
    # its bucket labels line up with azalea.social_blade_instagram's dates,
    # which already represent "followers known as of this exact instant".
    # Where both sources have a row for the same (time, username), INTERNAL
    # wins over SOCIAL_BLADE.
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


def downgrade() -> None:
    op.execute("DROP VIEW instagram_stats;")
