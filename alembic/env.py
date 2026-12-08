import os
from logging.config import fileConfig

from alembic import context
from alembic.script import ScriptDirectory
from azalea.tables import metadata as azalea_metadata
from sequel import metadata
import sequel.tables  # noqa: F401
import azalea.tables  # noqa: F401
from sequel.schemas import ALL_SCHEMAS
from sqlalchemy import engine_from_config
from sqlalchemy import pool
from autogen import create_missing_schemas  # noqa: F401

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config
config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = [metadata, azalea_metadata]


# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.

def include_name(name, type_, parent_names):
    if type_ == "schema":
        # below ensures the default schema (i.e., public) and all non-default schemas
        # are scanned when autogenerating revisions
        # see: https://alembic.sqlalchemy.org/en/latest/autogenerate.html
        # #omitting-schema-names-from-the-autogenerate-process
        return name in [None] + ALL_SCHEMAS
    else:
        return True


def process_revision_directives(context, revision, directives):
    migration_script = directives[0]
    head_revision = ScriptDirectory.from_config(
        context.config).get_current_head()

    if head_revision is None:
        new_rev_id = 1
    else:
        new_rev_id = int(head_revision) + 1
    migration_script.rev_id = str(new_rev_id)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        compare_type=True,
        literal_binds=True,
        include_schemas=True,
        include_name=include_name,
        dialect_opts={"paramstyle": "named"},
        process_revision_directives=process_revision_directives,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata,
            process_revision_directives=process_revision_directives,
            include_schemas=True, include_name=include_name, compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
