"""added azalea ciq splits table

Revision ID: 45
Revises: 44
Create Date: 2026-05-24 18:27:30.697435

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '45'
down_revision = '44'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Commented out: ciq_splits was created here as a hypertable but subsequently
    # rolled back to a plain table in migrations 52/53. Skipping creation here
    # avoids the intermediate hypertable state on a clean replay.
    # op.execute("""
    #         CREATE TABLE azalea.ciq_splits (
    #             split_time           TIMESTAMPTZ      NOT NULL,
    #             ciq_trading_item_id  INTEGER          NOT NULL,
    #             split_factor         DOUBLE PRECISION NOT NULL,
    #             next_split_time      TIMESTAMPTZ      NOT NULL,
    #             CONSTRAINT pk_ciq_splits PRIMARY KEY (split_time, ciq_trading_item_id)
    #         ) WITH (
    #             tsdb.hypertable,
    #             tsdb.orderby    = 'time DESC',
    #             tsdb.chunk_interval = '1 month'
    #         );
    #     """)
    pass


def downgrade() -> None:
    # Commented out: table was never created in upgrade, nothing to drop.
    # op.drop_table('ciq_splits', schema='azalea')
    pass
