from functools import partial

from alembic.autogenerate import comparators
from alembic.operations.ops import CreateTableOp, ExecuteSQLOp
from sequel.utils import get_qualified_table


@comparators.dispatch_for("schema")
def create_missing_schemas(
        autogen_context, upgrade_ops, old_schemas
) -> None:
    """Creates missing schemas.

    This depends on sqla/alembic to give us all existing
    schemas in the schema_names argument.
    """
    new_schemas = set()
    for op in upgrade_ops.ops:
        if isinstance(op, CreateTableOp) and op.schema:
            new_schemas.add(op.schema)

    to_add = new_schemas - set(old_schemas)
    if to_add:
        for schema in to_add:
            op = ExecuteSQLOp(f"CREATE SCHEMA {schema}")
            # must use partial so schema references correct schema in loop
            op.reverse = partial(lambda s: ExecuteSQLOp(
                f"DROP SCHEMA {s}"), schema)
            upgrade_ops.ops.insert(0, op)


@comparators.dispatch_for("table")
def audit_tables(
        autogen_context,
        modify_ops,
        schemaname,
        tablename,
        conn_table,
        metadata_table
):
    # disable audit table creation for now
    pass
    # tablename = get_qualified_table(tablename, schemaname)
    # op_1 = ExecuteSQLOp(f"SELECT audit.audit_table('{tablename}', true, true);")
    # op_2 = ExecuteSQLOp(f"SELECT audit.deaudit_table('{tablename}');")
    #
    # # CREATING TABLE
    # if conn_table is None and metadata_table is not None:
    #     op = op_1
    #     op.reverse = lambda: op_2
    #     modify_ops.ops.append(op)
    #
    # # DROPPING TABLE
    # elif conn_table is not None and metadata_table is None:
    #     op = op_2
    #     op.reverse = lambda: op_1
    #     modify_ops.ops.append(op)
