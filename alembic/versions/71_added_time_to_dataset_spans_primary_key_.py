"""added time to dataset_spans primary key for hypertable conversion

Revision ID: 71
Revises: 70
Create Date: 2026-07-24 18:13:28.208511

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '71'
down_revision = '70'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(op.f('pk_dataset_spans'), 'dataset_spans', type_='primary')
    op.create_primary_key(op.f('pk_dataset_spans'), 'dataset_spans', ['id', 'creation_time'])


def downgrade() -> None:
    op.drop_constraint(op.f('pk_dataset_spans'), 'dataset_spans', type_='primary')
    op.create_primary_key(op.f('pk_dataset_spans'), 'dataset_spans', ['id'])
