"""add linkup soc top codes mat view

Revision ID: 103
Revises: 102
Create Date: 2026-08-23 16:08:50.728170

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '103'
down_revision = '102'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Plain Postgres materialized view, not a continuous aggregate -- CAggs
    # don't support window functions (needed for DENSE_RANK below),
    # confirmed against Tiger Data's docs. WITH NO DATA creates the view
    # definition without populating it, so this migration stays fast
    # regardless of table size -- see
    # ../ad_hoc/3_added_linkup_soc_top_codes_view.md for the initial
    # REFRESH, which is the slow part.
    #
    # linkup_soc_top_codes: the "decision" -- which 10 codes per company are
    # worth showing individually. employment.js's soc_counts query joins
    # against this instead of computing DENSE_RANK() itself every request --
    # window functions block Postgres from parallelizing the rest of the
    # query, so replacing that with a plain join is most of the win, not
    # just skipping the ranking computation itself. Refreshed rarely
    # (rankings barely move) via a separate scheduled job, not tied to
    # linkup_soc_aggregate's own daily refresh.
    op.execute("""
        CREATE MATERIALIZED VIEW azalea.linkup_soc_top_codes AS
        WITH totals AS (
            SELECT company_id, code, SUM(count) AS total
            FROM azalea.linkup_soc_aggregate
            GROUP BY company_id, code
        ),
        ranked AS (
            SELECT company_id, code,
                   DENSE_RANK() OVER (PARTITION BY company_id ORDER BY total DESC, code) AS rn
            FROM totals
        )
        SELECT company_id, code FROM ranked WHERE rn <= 10
        WITH NO DATA;
    """)
    op.execute("""
        CREATE UNIQUE INDEX ix_linkup_soc_top_codes_company_id_code
            ON azalea.linkup_soc_top_codes (company_id, code);
    """)


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS azalea.linkup_soc_top_codes;")
