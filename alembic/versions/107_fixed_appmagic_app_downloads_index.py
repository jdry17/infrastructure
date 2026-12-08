"""fixed appmagic/ app downloads index

Revision ID: 107
Revises: 106
Create Date: 2026-08-24 21:42:20.983689

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '107'
down_revision = '106'
branch_labels = None
depends_on = None


# Autogenerate produced an empty migration here: the new index has the same
# name and same key columns (store_app_id, time) as the old one, only the
# INCLUDE columns differ, and Alembic's autogenerate doesn't diff INCLUDE
# columns on an otherwise-unchanged index. Written by hand instead.
def upgrade() -> None:
    op.drop_index(op.f('ix_app_downloads_store_app_id_time'), table_name='app_downloads', schema='azalea')
    op.create_index(
        op.f('ix_app_downloads_store_app_id_time'), 'app_downloads',
        ['store_app_id', 'time'], unique=False, schema='azalea',
        postgresql_include=['store_category_id', 'country', 'store_id', 'downloads'],
    )
    op.drop_index(op.f('ix_appmagic_rankings_store_app_id_time'), table_name='appmagic_rankings', schema='azalea')
    op.create_index(
        op.f('ix_appmagic_rankings_store_app_id_time'), 'appmagic_rankings',
        ['store_app_id', 'time'], unique=False, schema='azalea',
        postgresql_include=['category_id', 'country', 'ranking', 'store_id'],
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_appmagic_rankings_store_app_id_time'), table_name='appmagic_rankings', schema='azalea',
        postgresql_include=['category_id', 'country', 'ranking', 'store_id'],
    )
    op.create_index(
        op.f('ix_appmagic_rankings_store_app_id_time'), 'appmagic_rankings',
        ['store_app_id', 'time'], unique=False, schema='azalea',
    )
    op.drop_index(
        op.f('ix_app_downloads_store_app_id_time'), table_name='app_downloads', schema='azalea',
        postgresql_include=['store_category_id', 'country', 'store_id', 'downloads'],
    )
    op.create_index(
        op.f('ix_app_downloads_store_app_id_time'), 'app_downloads',
        ['store_app_id', 'time'], unique=False, schema='azalea',
    )
