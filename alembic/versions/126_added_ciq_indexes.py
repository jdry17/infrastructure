"""added ciq indexes

Revision ID: 126
Revises: 125
Create Date: 2026-09-19 16:53:29.199259

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '126'
down_revision = '125'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # concurrently, so the build doesn't block the ciq/financials loaders writing
    # to these tables; that can't run inside a transaction, hence autocommit_block
    with op.get_context().autocommit_block():
        op.create_index(op.f('ix_ciq_fin_instance_ciq_financial_period_id'), 'ciq_fin_instance', ['ciq_financial_period_id'], unique=False, schema='azalea', postgresql_concurrently=True)
        op.create_index(op.f('ix_ciq_fin_period_ciq_company_id_ciq_period_type_id'), 'ciq_fin_period', ['ciq_company_id', 'ciq_period_type_id'], unique=False, schema='azalea', postgresql_concurrently=True)


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.drop_index(op.f('ix_ciq_fin_period_ciq_company_id_ciq_period_type_id'), table_name='ciq_fin_period', schema='azalea', postgresql_concurrently=True)
        op.drop_index(op.f('ix_ciq_fin_instance_ciq_financial_period_id'), table_name='ciq_fin_instance', schema='azalea', postgresql_concurrently=True)
