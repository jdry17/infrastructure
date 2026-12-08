# Ad hoc

Runbooks for long-running or risky database operations (large data backfills,
hypertable conversions, etc.) that don't belong inside an alembic migration -
run manually, outside alembic, instead.

Rule: running `alembic autogenerate` immediately before starting and again
after fully completing one of these runbooks should never suggest any
changes. The runbook only changes how/when data and structure get into the
database - not the end state `sequel`'s table definitions already expect.
