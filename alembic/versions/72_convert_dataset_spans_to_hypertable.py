"""convert dataset_spans to hypertable

Revision ID: 72
Revises: 71
Create Date: 2026-07-24 18:18:12.602047

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '72'
down_revision = '71'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PK already widened to (id, creation_time) by migration 71 - required by
    # create_hypertable before converting an existing populated table in place.
    #
    # create_default_indexes=false: dataset_spans_creation_time_dataset_id_idx
    # already covers the partitioning column, so Timescale's own default index
    # on creation_time would just be redundant.
    #
    # Loaders must be paused before running this (only writers to dataset_spans
    # are load_data/fix_dataset in azalea/datasets.py), and a manual backup of
    # dataset_spans taken outside alembic before running, per the migration plan.
    # Generalized hypertable API (TimescaleDB 2.13+): chunk interval is now
    # passed via by_range()'s second argument rather than a separate
    # chunk_time_interval parameter - the older two-arg signature is only
    # kept around for backwards compatibility, so using the current form here.
    #
    # TABLE STRUCTURE PRIOR TO HYPERTABLE CONVERSION:
    # tsdb_transaction=> \d dataset_spans
    #                                            Table "public.dataset_spans"
    #      Column      |            Type             | Collation | Nullable |                  Default
    # -----------------+-----------------------------+-----------+----------+-------------------------------------------
    #  id              | integer                     |           | not null | nextval('dataset_spans_id_seq'::regclass)
    #  creation_time   | timestamp without time zone |           | not null |
    #  dataset_id      | integer                     |           | not null |
    #  key             | character varying           |           | not null |
    #  start_time      | timestamp without time zone |           | not null |
    #  end_time        | timestamp without time zone |           | not null |
    #  row_count       | integer                     |           |          |
    #  data_start_time | timestamp without time zone |           |          |
    #  data_end_time   | timestamp without time zone |           |          |
    # Indexes:
    #     "pk_dataset_spans" PRIMARY KEY, btree (id)
    #     "dataset_spans_creation_time_dataset_id_idx" btree (creation_time, dataset_id) INCLUDE (row_count, key)
    #     "dataset_spans_dataset_id_key_start_time_end_time_idx" btree (dataset_id, key, start_time, end_time) INCLUDE (row_count, creation_time)
    # Foreign-key constraints:
    #     "fk_dataset_spans_dataset_id_datasets" FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
    op.execute("""
        SELECT create_hypertable(
            'dataset_spans',
            by_range('creation_time', INTERVAL '1 day'),
            create_default_indexes => false,
            migrate_data => true
        );
    """)


def downgrade() -> None:
    # TimescaleDB has no built-in "un-hypertable" operation, so this copies the
    # data out to a plain table, drops the hypertable, and renames the copy
    # into place - same technique used for azalea.prices (commit 1ee094e).
    #
    # LIKE ... INCLUDING DEFAULTS only (not INCLUDING INDEXES/ALL): Postgres
    # renames copied indexes/constraints using default naming rules regardless
    # of how the originals were named, so copying them would leave unpredictable
    # names. Easier to start bare and add each one back explicitly below.
    op.execute("CREATE TABLE dataset_spans_new (LIKE dataset_spans INCLUDING DEFAULTS);")

    # dataset_spans_id_seq is still owned by dataset_spans.id at this point;
    # without transferring ownership first, DROP TABLE dataset_spans below would
    # cascade-drop the sequence too, breaking every future insert.
    op.execute("ALTER SEQUENCE dataset_spans_id_seq OWNED BY dataset_spans_new.id;")

    op.execute("INSERT INTO dataset_spans_new (SELECT * FROM dataset_spans);")
    op.execute("DROP TABLE dataset_spans;")
    op.execute("ALTER TABLE dataset_spans_new RENAME TO dataset_spans;")

    op.execute("""
        ALTER TABLE dataset_spans
            ADD CONSTRAINT pk_dataset_spans PRIMARY KEY (id, creation_time);
    """)

    op.execute("""
        ALTER TABLE dataset_spans
            ADD CONSTRAINT fk_dataset_spans_dataset_id_datasets
            FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE;
    """)

    op.execute("""
        CREATE INDEX dataset_spans_creation_time_dataset_id_idx
            ON dataset_spans (creation_time, dataset_id)
            INCLUDE (row_count, key);
    """)

    op.execute("""
        CREATE INDEX dataset_spans_dataset_id_key_start_time_end_time_idx
            ON dataset_spans (dataset_id, key, start_time, end_time)
            INCLUDE (row_count, creation_time);
    """)
