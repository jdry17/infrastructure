"""added timescale

Revision ID: 43
Revises: 42
Create Date: 2026-05-22 16:08:05.991697

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '43'
down_revision = '42'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Commented out: hypertables created in 44/45 were rolled back to plain tables
    # in 52/53, making this extension install unnecessary for a clean replay.
    # op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;")
    pass


def downgrade() -> None:
    # op.execute("DROP EXTENSION IF EXISTS timescaledb CASCADE;")
    pass
