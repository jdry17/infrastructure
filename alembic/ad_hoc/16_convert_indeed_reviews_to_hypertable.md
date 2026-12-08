# Convert azalea.indeed_reviews to a hypertable

No companion migration of its own: the end state matches `sequel` (same columns,
same PK, which already includes `submission_date`). The table was created by
migration 146.

The table was empty when this was written (2026-10-22), so run it before the first
`indeed/reviews` load: converting an empty table is instant, needs no
`migrate_data`, and holds no lock worth worrying about. Once it holds data, follow
`14_convert_trustpilot_reviews_to_hypertable.md` instead, with `migrate_data =>
true` and the loader stopped.

Run each step directly against the database (e.g. via `psql`), in order.

**Before starting:**
- Check the table is still empty (`SELECT count(*) FROM azalea.indeed_reviews;`),
  and that no `indeed-reviews` workflow or local `ds load indeed/reviews` is
  running.

## Chunk interval: 1 month

Indeed gives a review's date only, so `submission_date` is always midnight, which
makes no difference to chunking. How many reviews there are is unknown until the
backfill runs -- about 14k companies are mapped, the largest (Walmart) with ~283k
reviews -- so this takes trustpilot's 1 month, which kept a busy month's chunk at
~100MB there, inside 25% of `shared_buffers` (512MB). If a recent month's chunk
comes out much bigger than that, shorten the interval for new chunks with
`set_chunk_time_interval`; existing chunks keep theirs. No columnstore: the loader
upserts, and its regular runs would rewrite recent weeks.

## 1. Convert

`create_hypertable` (unlike `CREATE TABLE ... WITH (tsdb.hypertable)`) adds no
columnstore policy. `create_default_indexes => false`, since the table already
has the indexes it needs: the PK and `(company_url, submission_date)`.

```sql
SELECT create_hypertable('azalea.indeed_reviews',
                         by_range('submission_date', INTERVAL '1 month'),
                         create_default_indexes => false);
```

## 2. Verify

```sql
SELECT hypertable_name, num_dimensions, num_chunks
FROM timescaledb_information.hypertables
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'indeed_reviews';

SELECT column_name, time_interval FROM timescaledb_information.dimensions
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'indeed_reviews';

SELECT job_id, proc_name FROM timescaledb_information.jobs
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'indeed_reviews';
```

There should be one row for the hypertable, with 1 dimension and 0 chunks; the
dimension should be `submission_date` at 1 month; and there should be no jobs.

The loader can run from here.

## 3. Once the backfill has run

Check the size of recent chunks against the 1 month interval above:

```sql
SELECT chunk_name, range_start, pg_size_pretty(total_bytes)
FROM chunks_detailed_size('azalea.indeed_reviews') d
JOIN timescaledb_information.chunks c USING (chunk_schema, chunk_name)
ORDER BY range_start DESC LIMIT 12;
```

## Reverting

While still empty: drop and recreate it from migration 146 (`alembic downgrade
145` then `alembic upgrade 146`). Once it holds data: copy into a new plain table
with the same schema, swap it into place and drop the hypertable, as in
`4_convert_linkup_analytics_to_hypertable.md`'s "Reverting".
