# Backfill azalea.linkup_soc_aggregate

Companion to `101_add_linkup_soc_aggregate.py`. That migration creates the
continuous aggregate `WITH NO DATA`, so it's empty until this backfill runs.

Run after the migration, directly against the database:

```sql
CALL refresh_continuous_aggregate('azalea.linkup_soc_aggregate', NULL, NULL);
```

`NULL, NULL` means the full range -- covers all of `linkup_soc`'s existing
history. `add_continuous_aggregate_policy` (already set up by the migration)
takes over incremental refreshes from then on, so this only needs to run
once.

This does its own internal commits per chunk as it processes, so like the
hypertable conversion's batched copy, it's resumable: if interrupted, just
re-run the same command -- already-refreshed buckets aren't reprocessed.

## Reverting

`101_add_linkup_soc_aggregate.py`'s `downgrade()` drops the materialized
view outright, which takes this backfilled data with it -- no separate
reverse step needed here.
