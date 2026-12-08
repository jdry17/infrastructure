"""added ahrefs traffic merged view

Revision ID: 129
Revises: 128
Create Date: 2026-09-28 21:32:04.205154

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '129'
down_revision = '128'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Both tables hold monthly figures labelled with the start of their month,
    # so they union directly. azalea.ahrefs_traffic_v2 comes from Ahrefs' own
    # API and wins wherever the two overlap; azalea.ahrefs_traffic is scraped
    # from ahrefstop.com and carries the older history the API load didn't cover.
    #
    # v2 keys on as_of as well, so one (date, domain) can hold several vintages
    # of the same month once it has been pulled more than once -- the most
    # recent is the one taken here.
    op.execute("""
        CREATE VIEW ahrefs_traffic_merged AS
        WITH unioned AS (
            SELECT date AS time, domain, org_traffic AS traffic,
                   0 AS source_priority, as_of
            FROM azalea.ahrefs_traffic_v2
            WHERE history_grouping = 'monthly' AND model = 'adaptive'
            UNION ALL
            SELECT time, domain, traffic,
                   1 AS source_priority, NULL::timestamp AS as_of
            FROM azalea.ahrefs_traffic
        )
        SELECT DISTINCT ON (time, domain) time, domain, traffic
        FROM unioned
        ORDER BY time, domain, source_priority, as_of DESC;
    """)


def downgrade() -> None:
    op.execute("DROP VIEW ahrefs_traffic_merged;")
