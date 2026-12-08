"""added azalea prices table

Revision ID: 44
Revises: 43
Create Date: 2026-05-23 17:21:46.445573

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '44'
down_revision = '43'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA azalea")
    # Commented out: ciq_prices was created here as a hypertable but subsequently
    # rolled back to a plain table in migrations 52/53. Skipping creation here
    # avoids the intermediate hypertable state on a clean replay.
    # op.execute("""
    #         CREATE TABLE azalea.ciq_prices (
    #             time                 TIMESTAMPTZ      NOT NULL,
    #             ciq_trading_item_id  INTEGER          NOT NULL,
    #             open                 DOUBLE PRECISION,
    #             high                 DOUBLE PRECISION,
    #             low                  DOUBLE PRECISION,
    #             close                DOUBLE PRECISION,
    #             mid                  DOUBLE PRECISION,
    #             bid                  DOUBLE PRECISION,
    #             ask                  DOUBLE PRECISION,
    #             volume               DOUBLE PRECISION,
    #             vwap                 DOUBLE PRECISION,
    #             CONSTRAINT pk_ciq_prices PRIMARY KEY (time, ciq_trading_item_id)
    #         ) WITH (
    #             tsdb.hypertable,
    #             tsdb.columnstore,
    #             tsdb.segmentby  = 'ciq_trading_item_id',
    #             tsdb.orderby    = 'time DESC',
    #             tsdb.chunk_interval = '1 month'
    #         );
    #     """)


def downgrade() -> None:
    # Commented out: table was never created in upgrade, nothing to drop.
    # op.drop_table('ciq_prices', schema='azalea')
    op.execute("DROP SCHEMA azalea")
