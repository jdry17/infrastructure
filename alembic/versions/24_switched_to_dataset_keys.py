"""switched to dataset keys

Revision ID: 24
Revises: 23
Create Date: 2026-02-18 10:59:48.102413

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '24'
down_revision = '23'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # dataset_spans: rename symbol -> key and update the index that references it
    op.alter_column('dataset_spans', 'symbol', new_column_name='key')
    op.drop_index('dataset_spans_dataset_id_symbol_start_time_end_time_idx',
                  table_name='dataset_spans')
    op.create_index(
        'dataset_spans_dataset_id_key_start_time_end_time_idx',
        'dataset_spans',
        ['dataset_id', 'key', 'start_time', 'end_time'],
        postgresql_include=['row_count', 'creation_time'],
    )

    # dataset_symbols -> dataset_keys: drop id col, rename symbol -> key, rename table
    op.execute("SELECT audit.deaudit_table('dataset_symbols');")
    op.drop_constraint(op.f('fk_dataset_symbols_dataset_id_datasets'),
                       'dataset_symbols', type_='foreignkey')
    op.drop_constraint(op.f('uq_dataset_symbols_dataset_id'),
                       'dataset_symbols', type_='unique')
    op.drop_constraint(op.f('pk_dataset_symbols'), 'dataset_symbols', type_='primary')
    op.drop_column('dataset_symbols', 'id')
    op.alter_column('dataset_symbols', 'symbol', new_column_name='key')
    op.rename_table('dataset_symbols', 'dataset_keys')
    op.create_primary_key(op.f('pk_dataset_keys'), 'dataset_keys', ['dataset_id', 'key'])
    op.create_foreign_key(op.f('fk_dataset_keys_dataset_id_datasets'),
                          'dataset_keys', 'datasets', ['dataset_id'], ['id'],
                          ondelete='CASCADE')
    op.execute("SELECT audit.audit_table('dataset_keys', true, true);")

    # new dataset_key_labels table
    op.create_table(
        'dataset_key_labels',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('dataset_id', sa.Integer(), nullable=False),
        sa.Column('key', sa.String(), nullable=False),
        sa.Column('label_name', sa.String(), nullable=False),
        sa.Column('label_value', sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ['dataset_id', 'key'],
            ['dataset_keys.dataset_id', 'dataset_keys.key'],
            name=op.f('fk_dataset_key_labels_dataset_id_dataset_keys'),
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_dataset_key_labels')),
        sa.UniqueConstraint('dataset_id', 'key', 'label_name', 'label_value',
                            name=op.f('uq_dataset_key_labels_dataset_id')),
    )
    op.execute("SELECT audit.audit_table('dataset_key_labels', true, true);")


def downgrade() -> None:
    op.execute("SELECT audit.deaudit_table('dataset_key_labels');")
    op.drop_table('dataset_key_labels')

    op.execute("SELECT audit.deaudit_table('dataset_keys');")
    op.drop_constraint(op.f('fk_dataset_keys_dataset_id_datasets'),
                       'dataset_keys', type_='foreignkey')
    op.drop_constraint(op.f('pk_dataset_keys'), 'dataset_keys', type_='primary')
    op.alter_column('dataset_keys', 'key', new_column_name='symbol')
    op.rename_table('dataset_keys', 'dataset_symbols')
    op.execute("ALTER TABLE dataset_symbols ADD COLUMN id SERIAL")
    op.create_primary_key(op.f('pk_dataset_symbols'), 'dataset_symbols', ['id'])
    op.create_unique_constraint(op.f('uq_dataset_symbols_dataset_id'),
                                'dataset_symbols', ['dataset_id', 'symbol'])
    op.create_foreign_key(op.f('fk_dataset_symbols_dataset_id_datasets'),
                          'dataset_symbols', 'datasets', ['dataset_id'], ['id'],
                          ondelete='CASCADE')
    op.execute("SELECT audit.audit_table('dataset_symbols', true, true);")

    op.alter_column('dataset_spans', 'key', new_column_name='symbol')
    op.drop_index('dataset_spans_dataset_id_key_start_time_end_time_idx',
                  table_name='dataset_spans')
    op.create_index(
        'dataset_spans_dataset_id_symbol_start_time_end_time_idx',
        'dataset_spans',
        ['dataset_id', 'symbol', 'start_time', 'end_time'],
        postgresql_include=['row_count', 'creation_time'],
    )

