"""add dataset stats materialized view

Revision ID: 3
Revises: 2
Create Date: 2025-12-19 12:17:00.732681

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3'
down_revision = '2'
branch_labels = None
depends_on = None


def upgrade() -> None:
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


def downgrade() -> None:
    op.execute("""
    DROP MATERIALIZED VIEW dataset_stats;
    """)
