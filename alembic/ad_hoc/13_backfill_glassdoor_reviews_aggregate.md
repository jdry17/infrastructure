# Backfill azalea.glassdoor_reviews_aggregate

Companion to `138_added_glassdoor_reviews_aggregate.py`. That migration creates
the continuous aggregate `WITH NO DATA`, so nothing is materialized until this
backfill runs. It's what the Glassdoor panels in `employment.js` read.

**Prerequisite:** `12_convert_glassdoor_reviews_to_hypertable.md`, before
migration 138 is applied at all.

## Run the backfill

```sql
\timing on
CALL refresh_continuous_aggregate('azalea.glassdoor_reviews_aggregate', NULL,
                                  now()::timestamp - INTERVAL '1 day');
```

`NULL` start covers all of `glassdoor_reviews`' history (2008-01 onward, ~6M
reviews as of 2026-10-15). The end stops at the policy's `end_offset` rather
than `NULL`, so the day still filling is left to real-time aggregation (see
`10_backfill_dataset_coverage.md` for why an open end delays new data).
`review_date_time` is naive, hence `::timestamp`.

It commits per chunk, so it's resumable: if interrupted, re-run the same
command.

## Verify

```sql
-- from the aggregate
SELECT sum(ceo_sum) / sum(ceo_count) AS ceo,
       sum(culture_and_values_sum) / sum(culture_and_values_count) AS culture
FROM azalea.glassdoor_reviews_aggregate
WHERE employer_id = 6756 AND time >= '2024-01-01' AND time < '2025-01-01';

-- computed directly, for comparison
SELECT avg(CASE rating_ceo WHEN 'APPROVE' THEN 1 WHEN 'DISAPPROVE' THEN -1 END) AS ceo,
       avg(rating_culture_and_values) FILTER (WHERE rating_culture_and_values > 0) AS culture
FROM azalea.glassdoor_reviews
WHERE employer_id = 6756
  AND COALESCE(employment_status, 'REGULAR') IN ('REGULAR', 'PART_TIME')
  AND review_date_time >= '2024-01-01' AND review_date_time < '2025-01-01';
```

These must match.

## Refreshing after a historical reload

The migration's policy only refreshes the last 30 days. If the
`glassdoor/reviews` loader is re-run over an older period, refresh that period
by hand, e.g.:

```sql
CALL refresh_continuous_aggregate('azalea.glassdoor_reviews_aggregate',
                                  '2015-01-01', '2020-01-01');
```
