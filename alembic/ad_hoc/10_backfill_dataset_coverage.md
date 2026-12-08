# Backfill dataset_coverage

Companion to `127_added_dataset_coverage_continuous_aggregate.py`. That migration
creates the continuous aggregate `WITH NO DATA`, so nothing is materialized
until this backfill runs. It's what the coverage panel on `/admin/dataset/:id`
reads: each key's covered time, as a `tsmultirange` per weekly
`creation_time` bucket, merged again per key at query time.

## Run the backfill

```sql
CALL refresh_continuous_aggregate('dataset_coverage', NULL,
                                  now() AT TIME ZONE 'UTC' - INTERVAL '7 days');
```

`NULL` start covers all of `dataset_spans`' history (~34.5M spans as of
2026-09-28). The end stops a week short of now -- the same `end_offset` the
migration's policy uses -- rather than `NULL`. An open end risks
materializing the week still filling: the view would then read that bucket
from its materialized rows rather than live, and the policy wouldn't
re-refresh it until it's a week old, so spans loaded meanwhile could stay
invisible for up to ~2 weeks. Stopping here leaves it to real-time
aggregation, so new spans show up the moment they're written.
`now() AT TIME ZONE 'UTC'` because `creation_time` is a naive UTC timestamp.

This does its own internal commits per chunk (`dataset_spans` has 1-day
chunks), so it's resumable: if interrupted, re-run the same command --
already-refreshed buckets aren't reprocessed.

**Timing:** not measured for the full refresh. For reference, a plain
`GROUP BY dataset_id` over all of `dataset_spans` took over 2 minutes, and
`range_agg` also has to sort each `(bucket, dataset_id, key)` group's spans,
so expect several minutes. The biggest single contributor is
`ciq/financials/collections` (~20M spans). Run with `\timing on`, and watch
progress from a second session via `pg_stat_activity` or by re-running
`SELECT count(*) FROM dataset_coverage`.

## Before the backfill finishes: slow, not wrong

The migration sets `materialized_only = false`, so the view unions
materialized buckets with a live query over everything not yet
materialized. Before this backfill, that's *everything*: the view returns
complete, correct results, but computes them from raw spans every time --
~7s for `ciq/prices` alone. That's the slowness this backfill removes.

## Verify

The watermark (where materialized data ends and the live query begins)
should be around the start of last week -- not later than now minus 7 days:

```sql
SELECT _timescaledb_functions.to_timestamp_without_timezone(
           _timescaledb_functions.cagg_watermark(mat_hypertable_id)) AS watermark
FROM _timescaledb_catalog.continuous_agg
WHERE user_view_name = 'dataset_coverage';
```

Row counts, e.g. for `ciq/prices` (2.09M spans; 22,644 keys and ~340k
rows as of 2026-09-28):

```sql
SELECT count(*) AS rows, count(DISTINCT key) AS keys
FROM dataset_coverage
WHERE dataset_id = (SELECT id FROM datasets WHERE name = 'ciq/prices');
```

`keys` should equal `count(DISTINCT key)` over that dataset's
`dataset_spans`.

Spot-check one key's merged coverage against the raw spans, e.g. key
`10005311` of `ciq/prices`:

```sql
-- from the aggregate
SELECT range_agg(ranges)
FROM dataset_coverage
WHERE dataset_id = (SELECT id FROM datasets WHERE name = 'ciq/prices')
  AND key = '10005311';

-- computed directly, for comparison
SELECT range_agg(tsrange(start_time, greatest(start_time, end_time)))
FROM dataset_spans
WHERE dataset_id = (SELECT id FROM datasets WHERE name = 'ciq/prices')
  AND key = '10005311';
```

These two must match exactly (`{[2000-01-01, 2026-09-28)}` or so, as of
2026-09-28 -- one continuous range).

## Ongoing refreshes

`127_added_dataset_coverage_continuous_aggregate.py`'s policy refreshes every 10
minutes (`start_offset => NULL, end_offset => 7 days`), so this only needs to
run once. Inserts never wait on it -- they land in the current bucket, which
is always read live. What it catches up on is spans deleted
(`delete_dataset_spans`) from buckets already materialized: those read stale
until its next run.

## Reverting

`127_added_dataset_coverage_continuous_aggregate.py`'s `downgrade()` removes the
refresh policy and drops the view, which takes this backfilled data with it
-- no separate reverse step needed here. Upgrading again needs this backfill
re-run.
