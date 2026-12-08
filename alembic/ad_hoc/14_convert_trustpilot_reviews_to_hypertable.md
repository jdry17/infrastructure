# Convert azalea.trustpilot_reviews to a hypertable

Must run before `144_added_trustpilot_reviews_aggregate.py`, whose continuous
aggregate needs a hypertable; nothing in the migration chain enforces that
ordering. No companion migration of its own: the end state matches `sequel`
(same columns, same PK, which already includes `published_date_time`).

The table is ~9.1GB / 12.7M reviews from 2007-08 onwards, measured 2026-10-22
while the backfill was still running -- so, as with `glassdoor_reviews`
(`12_...md`), `create_hypertable(..., migrate_data => true)` converts it in
place rather than a batched copy and swap. That holds an exclusive lock on the
table for the whole copy, so nothing can read or write it meanwhile; at this
size expect several minutes, perhaps 10-20.

Run each step directly against the database (e.g. via `psql`), in order.

**Before starting:**
- Make sure no `trustpilot-reviews` or `trustpilot-reviews-auth` workflow is
  running, and don't submit one until step 2 is done (`argo list -n main |
  grep trustpilot-reviews`). Both are WorkflowTemplates with no schedule, so
  there's nothing to suspend. A loader stopped mid-domain loses only that
  domain's progress: finished domains have spans and are skipped on re-run.
- Take a manual backup of `azalea.trustpilot_reviews`.

## Chunk interval: 1 month

~230 chunks. Reviews are sparse early on and dense recently -- ~1.5M a year
for 2024-26 -- so a busy month is ~130k reviews, ~100MB including indexes,
inside 25% of `shared_buffers` (512MB); a year would be ~1GB. No columnstore:
the loader upserts, and its regular runs rewrite the last few weeks.

## 1. Convert

`create_hypertable` (unlike `CREATE TABLE ... WITH (tsdb.hypertable)`) adds no
columnstore policy. `create_default_indexes => false`, since the table already
has the indexes it needs: the PK and `(business_unit, published_date_time)`.

```sql
\timing on
SELECT create_hypertable('azalea.trustpilot_reviews',
                         by_range('published_date_time', INTERVAL '1 month'),
                         create_default_indexes => false,
                         migrate_data => true);
```

## 2. Verify

```sql
SELECT count(*) AS reviews, count(DISTINCT business_unit) AS business_units,
       min(published_date_time), max(published_date_time)
FROM azalea.trustpilot_reviews;

SELECT count(*) AS chunks FROM timescaledb_information.chunks
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'trustpilot_reviews';

SELECT job_id, proc_name FROM timescaledb_information.jobs
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'trustpilot_reviews';
```

The counts and range should match what they were before converting (12.7M
reviews and 4,017 business units on 2026-10-22, plus whatever has been loaded
since); there should be ~230 chunks and no jobs.

The loaders can run again from here.

## 3. Next

Apply migration 144 (`alembic upgrade head`), then backfill the aggregate, as
`13_backfill_glassdoor_reviews_aggregate.md` does for glassdoor's.

## Reverting

Before migration 144, or after downgrading it: copy into a new plain table
with the same schema, swap it into place and drop the hypertable, as in
`4_convert_linkup_analytics_to_hypertable.md`'s "Reverting".
