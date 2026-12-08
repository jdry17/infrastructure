"""make dataset_spans_aggregate return real-time data

Revision ID: 77
Revises: 76
Create Date: 2026-07-29 08:09:17.665188

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '77'
down_revision = '76'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Migration 73 assumed the current (still-filling) hour would be covered by
    # real-time aggregation, but materialized_only defaults to true, so the view
    # only ever returns materialized buckets. Combined with the policy's
    # end_offset of 1 hour, that means the most recent ~1-2 hours of spans are
    # invisible to the view - so "last 24h" stats lag noticeably and a freshly
    # written dataset can look empty right after ingest.
    #
    # Turning materialized_only off makes the view union the materialized
    # buckets with a live query over the raw hypertable for the not-yet-
    # materialized tail, which is what migration 73 intended. Cost is a small
    # scan of the most recent chunk per query; the bulk of the history still
    # comes from the materialized data.
    op.execute("""
        ALTER MATERIALIZED VIEW dataset_spans_aggregate
        SET (timescaledb.materialized_only = false);
    """)


def downgrade() -> None:
    op.execute("""
        ALTER MATERIALIZED VIEW dataset_spans_aggregate
        SET (timescaledb.materialized_only = true);
    """)
