# Convert azalea.glassdoor_reviews to a hypertable

Must run before `138_added_glassdoor_reviews_aggregate.py`, whose continuous
aggregate needs a hypertable; nothing in the migration chain enforces that
ordering. No companion migration of its own: the end state matches `sequel`
(same columns, same PK, which already includes `review_date_time`).

The table is small -- ~3.2GB / 6.0M reviews from 2008-01 onwards, measured
2026-10-15 -- so unlike `linkup_analytics` (`4_...md`) there's no batched copy
and swap: `create_hypertable(..., migrate_data => true)` converts it in place.
That holds an exclusive lock on the table for the whole copy, so nothing can
read or write it meanwhile; expect a minute or two.

Run each step directly against the database (e.g. via `psql`), in order.

**Before starting:**
- Make sure no `glassdoor-reviews` workflow is running, and don't submit one
  until step 2 is done (`argo list -n main | grep glassdoor-reviews`). It's a
  WorkflowTemplate with no schedule, so there's nothing to suspend.
- Take a manual backup of `azalea.glassdoor_reviews`.

## Chunk interval: 1 year

~19 chunks. Reviews are sparse early on and denser recently, but even the
busiest year is a few hundred MB including indexes, well inside 25% of
`shared_buffers` (1GB), and the loader writes only a few thousand reviews a
day. No columnstore: the table is small, and the loader rewrites whole
windows of old reviews when re-run.

## 1. Convert

`create_hypertable` (unlike `CREATE TABLE ... WITH (tsdb.hypertable)`) adds no
columnstore policy. `create_default_indexes => false`, since the table already
has the indexes it needs: the PK and `(employer_id, review_date_time)`.

```sql
\timing on
SELECT create_hypertable('azalea.glassdoor_reviews',
                         by_range('review_date_time', INTERVAL '1 year'),
                         create_default_indexes => false,
                         migrate_data => true);
```

## 2. Verify

```sql
SELECT count(*) AS reviews, count(DISTINCT employer_id) AS employers,
       min(review_date_time), max(review_date_time)
FROM azalea.glassdoor_reviews;

SELECT count(*) AS chunks FROM timescaledb_information.chunks
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'glassdoor_reviews';

SELECT job_id, proc_name FROM timescaledb_information.jobs
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'glassdoor_reviews';
```

The counts and range should match what they were before converting (6.0M
reviews and 6,328 employers on 2026-10-15, plus whatever has been loaded
since); there should be ~19 chunks and no jobs.

The loader can run again from here.

## 3. Next

Apply migration 138 (`alembic upgrade head`), then backfill the aggregate per
`13_backfill_glassdoor_reviews_aggregate.md`.

## Reverting

Before migration 138, or after downgrading it: copy into a new plain table
with the same schema, swap it into place and drop the hypertable, as in
`4_convert_linkup_analytics_to_hypertable.md`'s "Reverting".
