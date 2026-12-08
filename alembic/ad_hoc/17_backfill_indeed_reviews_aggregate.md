# Backfill azalea.indeed_reviews_aggregate

Companion to `147_added_indeed_reviews_aggregate.py`. That migration creates
the continuous aggregate `WITH NO DATA`, so nothing is materialized until this
backfill runs.

**Prerequisite:** `16_convert_indeed_reviews_to_hypertable.md`, before
migration 147 is applied at all.

Run it once the `indeed-reviews` backfill has finished, or re-run it after: a
refresh only picks up what's loaded by the time it runs.

## Run the backfill

```sql
\timing on
```

then, as its own command (a backslash command takes the rest of its line):

```sql
CALL refresh_continuous_aggregate('azalea.indeed_reviews_aggregate', NULL,
                                  now()::timestamp - INTERVAL '1 day');
```

`NULL` start covers all of `indeed_reviews`' history (2011 onward, ~3.1M
reviews as of 2026-10-23, mid-backfill). The end stops at the policy's
`end_offset` rather than `NULL`, so the day still filling is left to real-time
aggregation (see `10_backfill_dataset_coverage.md` for why an open end delays
new data). `submission_date` is naive, hence `::timestamp`.

It commits per chunk, so it's resumable: if interrupted, re-run the same
command.

## Verify

```sql
-- from the aggregate
SELECT sum(overall_sum)::numeric / sum(overall_count) AS overall,
       sum(management_sum)::numeric / sum(management_count) AS management,
       sum(overall_count) AS reviews
FROM azalea.indeed_reviews_aggregate
WHERE company_url = '/cmp/Vera-Bradley' AND time >= '2024-01-01' AND time < '2025-01-01';

-- computed directly, for comparison
SELECT avg(overall_rating) FILTER (WHERE overall_rating > 0) AS overall,
       avg(management_rating) FILTER (WHERE management_rating > 0) AS management,
       count(*) FILTER (WHERE overall_rating > 0) AS reviews
FROM azalea.indeed_reviews
WHERE company_url = '/cmp/Vera-Bradley' AND review_status = 'APPROVED'
  AND submission_date >= '2024-01-01' AND submission_date < '2025-01-01';
```

These must match.

## Refreshing after a historical load

The migration's policy only refreshes the last 30 days. Reviews loaded for an
older period aren't picked up by it -- e.g. a company skipped for exceeding
`max_total_reviews` and loaded later, or one whose windows failed and were
filled in by a later run. After either, refresh by hand; for all of history, as
above, or a period, e.g.:

```sql
CALL refresh_continuous_aggregate('azalea.indeed_reviews_aggregate',
                                  '2015-01-01', '2020-01-01');
```
