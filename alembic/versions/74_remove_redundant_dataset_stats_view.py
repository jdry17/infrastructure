"""remove redundant dataset stats view

Revision ID: 74
Revises: 73
Create Date: 2026-07-24 20:04:39.413930

"""
from alembic import op

# revision identifiers, used by Alembic.
revision = '74'
down_revision = '73'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
            DROP MATERIALIZED VIEW dataset_stats;
            """)


def downgrade() -> None:
    op.execute("""
        CREATE MATERIALIZED VIEW dataset_stats AS
        SELECT
          dataset_id,
          COUNT(DISTINCT symbol) AS symbol_count_total,
          SUM(row_count) AS row_count_total,
          MAX(creation_time) AS last_creation_time
        FROM dataset_spans
        GROUP BY dataset_id;
        """)
