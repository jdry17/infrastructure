# Backfill azalea.trustpilot_reviews_aggregate

Companion to `144_added_trustpilot_reviews_aggregate.py`. That migration creates
the continuous aggregate `WITH NO DATA`, so nothing is materialized until this
backfill runs.

**Prerequisite:** `14_convert_trustpilot_reviews_to_hypertable.md`, before
migration 144 is applied at all.

## Run the backfill

```sql
\timing on
```

then, as its own command (a backslash command takes the rest of its line):

```sql
CALL refresh_continuous_aggregate('azalea.trustpilot_reviews_aggregate', NULL,
                                  now()::timestamp - INTERVAL '1 day');
```

`NULL` start covers all of `trustpilot_reviews`' history (2007-08 onward, ~12.7M
reviews as of 2026-10-22). The end stops at the policy's `end_offset` rather
than `NULL`, so the day still filling is left to real-time aggregation (see
`10_backfill_dataset_coverage.md` for why an open end delays new data).
`published_date_time` is naive, hence `::timestamp`.

It commits per chunk, so it's resumable: if interrupted, re-run the same
command.

## Verify

```sql
-- from the aggregate
SELECT sum(rating_sum)::numeric / sum(rating_count) AS rating, sum(rating_count) AS reviews
FROM azalea.trustpilot_reviews_aggregate
WHERE business_unit = 'tesco.com' AND time >= '2024-01-01' AND time < '2025-01-01';

-- computed directly, for comparison
SELECT avg(rating) AS rating, count(rating) AS reviews
FROM azalea.trustpilot_reviews
WHERE business_unit = 'tesco.com'
  AND published_date_time >= '2024-01-01' AND published_date_time < '2025-01-01';
```

These must match.

## Refreshing after a historical load

The migration's policy only refreshes the last 30 days. Reviews loaded for an
older period aren't picked up by it -- a backfill of a domain (e.g. one skipped
for exceeding `max_total_reviews`), or a `trustpilot/reviews_auth` run, which
fills partitions' oldest reviews. After either, refresh by hand; for all of
history, as above, or a period, e.g.:

```sql
CALL refresh_continuous_aggregate('azalea.trustpilot_reviews_aggregate',
                                  '2015-01-01', '2020-01-01');
```
