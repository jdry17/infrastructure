"""create app_downloads view

Revision ID: 66
Revises: 65
Create Date: 2026-07-06 12:21:05.653386

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '66'
down_revision = '65'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # azalea.appmagic_rankings.store_id/category_id use appmagic's own native
    # encoding, which appmagic_categories.store_id also uses. app_stores.id
    # is the opposite of appmagic's native store_id (there are only ever the
    # two stores, and they're swapped - the same "3 - store_id" swap the old
    # graph code did). store_category_id can be NULL on both sides (the
    # "overall" category), so that join uses IS NOT DISTINCT FROM rather
    # than =, which would never match NULL to NULL.
    op.execute("""
        CREATE VIEW app_downloads AS
        SELECT
            r.time,
            r.country,
            -- flip appmagic's native store_id (1 or 2) to our canonical
            -- app_stores.id, which uses the opposite of the two values
            (3 - r.store_id) AS store_id,
            r.store_app_id,
            c.store_category_id,
            (p.a * POWER(r.ranking + 10, p.b)) / 30 AS downloads
        FROM azalea.appmagic_rankings r
        JOIN appmagic.appmagic_categories c
            ON c.id = r.category_id AND c.store_id = r.store_id
        JOIN app_downloads_model_params p
            ON p.store_id = (3 - r.store_id)
            AND p.country = r.country
            -- both sides are nullable (NULL = "overall" category); plain =
            -- never matches NULL to NULL, so ordinary equality here would
            -- silently drop every "overall" row despite intending a match
            AND p.store_category_id IS NOT DISTINCT FROM c.store_category_id
        ORDER BY r.time;
    """)


def downgrade() -> None:
    op.execute("DROP VIEW app_downloads;")
