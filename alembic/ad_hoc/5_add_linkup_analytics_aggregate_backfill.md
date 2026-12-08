# Backfill azalea.linkup_analytics_aggregate

Companion to `104_add_linkup_analytics_aggregate.py`. That migration creates
the continuous aggregate `WITH NO DATA`, so it's empty (except for
real-time-aggregated recent data -- see below) until this backfill runs.

**Prerequisite:** `azalea.linkup_analytics` must already be a hypertable
before applying migration 104 at all -- see
`4_convert_linkup_analytics_to_hypertable.md`. Nothing in the migration
chain enforces this ordering; if `CREATE MATERIALIZED VIEW ... WITH
(timescaledb.continuous)` in migration 104 fails, that's why.

## Run the backfill

```sql
CALL refresh_continuous_aggregate('azalea.linkup_analytics_aggregate', NULL, NULL);
```

`NULL, NULL` means the full range -- covers all of `linkup_analytics`'s
existing history (2007-08-07 onward, ~19 years, 42.4M rows as of this
writing). `add_continuous_aggregate_policy` (already set up by the
migration) takes over incremental refreshes from then on, so this only
needs to run once.

Like `linkup_soc_aggregate`'s backfill, this does its own internal commits
per chunk, so it's resumable: if interrupted, just re-run the same command
-- already-refreshed buckets aren't reprocessed.

**Timing:** not measured directly for this aggregate. For reference, a live
`SELECT blevel, SUM(jobsactive) ... GROUP BY blevel` over the full,
pre-hypertable `linkup_analytics` table took 20.6s cold. This backfill does
a comparable full-table aggregation (`AVG` instead of `SUM`, grouped by
`(bucket, company_id)` instead of just `company_id`) plus the work of
writing results into the view and committing per chunk, so expect something
in the same rough range -- almost certainly well under
`linkup_soc_top_codes`'s 147s, since that involved a `DENSE_RANK()` window
function over a much larger aggregate; this is a single-pass `GROUP BY`
over a 6.5GB table. Run with `\timing on` and watch progress via
`pg_stat_progress_copy` or by re-querying `SELECT count(*) FROM
azalea.linkup_analytics_aggregate` from a second session if you want a
sense of how far along it is.

## Before the backfill finishes: partial results are expected, not a bug

Migration 104 also sets `materialized_only = false`, so the view unions
materialized data with a live query over anything not yet materialized.
Before this backfill runs, "not yet materialized" is *everything* -- so
querying the view immediately after the migration will still return
data, but only for the current (real-time) month, computed live each time,
not from any materialized history. Don't mistake that partial result for a
failed or incomplete backfill; historical months simply aren't there yet
until the `CALL` above completes.

## Verify

```sql
SELECT
    count(*) AS bucket_company_rows,
    count(DISTINCT company_id) AS distinct_companies,
    min(bucket) AS earliest_month,
    max(bucket) AS latest_month
FROM azalea.linkup_analytics_aggregate;
```

Sanity-check `distinct_companies` against `linkup_analytics` directly
(`SELECT count(DISTINCT blevel) FROM azalea.linkup_analytics` -- 17,868 as
of this writing) -- they should match, since every company with any history
at all should produce at least one monthly bucket. `earliest_month` should
align with `linkup_analytics`'s earliest `jobsdate` (2007-08-07), rounded
down to the start of that month.

Spot-check one company's numbers against a manual calculation, e.g. for
company `24205` (Tesco's dominant entity) in a specific month:

```sql
-- from the aggregate
SELECT bucket, avg_jobs FROM azalea.linkup_analytics_aggregate
WHERE company_id = '24205' AND bucket = '2024-01-01';

-- computed directly, for comparison
SELECT AVG(jobsactive) FROM azalea.linkup_analytics
WHERE blevel = '24205' AND jobsdate >= '2024-01-01' AND jobsdate < '2024-02-01';
```

These two numbers must match exactly.

## Ongoing refreshes

`104_add_linkup_analytics_aggregate.py`'s policy refreshes daily
(`start_offset => 3 months, end_offset => 1 month, schedule_interval => 1
day`), so no separate scheduled job is needed beyond what the migration
already sets up.

## Reverting

`104_add_linkup_analytics_aggregate.py`'s `downgrade()` removes the refresh
policy and drops the materialized view outright, which takes this
backfilled data with it -- no separate reverse step needed here.
