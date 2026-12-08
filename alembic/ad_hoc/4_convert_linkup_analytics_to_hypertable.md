# Convert azalea.linkup_analytics to a hypertable

Companion to `104_convert_linkup_analytics_to_hypertable.py`, which is
deliberately empty (same pattern as `linkup_soc`'s conversion -- see
`1_convert_linkup_soc_to_hypertable.md`).

This table is far smaller than `linkup_soc` was: 6.5GB / 42.4M rows here vs.
73GB / 709M rows there. The 4-way parallel batched copy that conversion
needed would be overkill -- this runbook uses a single session instead, but
keeps the same resumable-batch shape since it costs nothing extra and
protects against a dropped connection mid-copy.

Partition column: `jobsdate`. Chunk interval: **1 year**. This table grows
at only ~0.945MB/day (vs. `linkup_soc`'s much higher density), so the
7-day chunks used there would produce hundreds of near-empty chunks here.
At 1-year chunks this is ~19 chunks total, each ~345MB including indexes --
comfortably inside this instance's memory (`shared_buffers` = 1GB,
`effective_cache_size` = 3GB).

Run each step below directly against the database (e.g. via `psql`), in
order, during a low-traffic maintenance window. Keep the session alive
throughout -- if it drops, just re-run step 2's `CALL`; it resumes rather
than restarts.

**Before starting:**
- Pause the `active-jobs` step of the `linkup` Argo workflow
  (`infrastructure/ansible/k8s/argo/workflows/data/linkup.yml`) and leave it
  paused until step 6 completes. `active-jobs` depends on `soc-counts` in
  that workflow but writes to a different table (`linkup_analytics`, not
  `linkup_soc`) -- only `active-jobs` needs to stay paused here.
- Take a manual backup of `azalea.linkup_analytics`.

## 1. Create the empty hypertable shell

No indexes yet -- building them once after the data is loaded is much
cheaper than maintaining them through every batch insert in step 2.

`tsdb.columnstore` defaults to `true` if omitted, which silently creates an
automatic compression policy -- not something we've decided to do here, so
it's set to `false` explicitly below. If you're reading this after already
running the statement without it: check whether anything's actually been
compressed yet (`SELECT count(*) FILTER (WHERE is_compressed) FROM
timescaledb_information.chunks WHERE hypertable_name =
'linkup_analytics_new'`) -- if it's still 0, just run `CALL
remove_columnstore_policy('azalea.linkup_analytics_new', if_exists =>
true);` and continue; nothing needs to be redone.

```sql
CREATE TABLE azalea.linkup_analytics_new
    (LIKE azalea.linkup_analytics INCLUDING DEFAULTS EXCLUDING INDEXES)
WITH (
    tsdb.hypertable,
    tsdb.partition_column = 'jobsdate',
    tsdb.chunk_interval = '1 year',
    tsdb.create_default_indexes = false,
    tsdb.columnstore = false
);
```

## 2. Batched, resumable data copy

Copies forward in fixed 1-year windows (aligned to the chunk interval),
committing after each one. Unlike `linkup_soc`'s procedure, this doesn't
need row-density-balanced boundaries across multiple sessions -- `jobsactive`
is a daily level metric with fairly even density over time, and the table
is small enough that a single session should finish in well under the time
`linkup_soc`'s index builds alone took. If it turns out to be too slow in
practice, split the range across 2 sessions the same way `linkup_soc` used
4 -- the procedure already supports arbitrary `range_start`/`range_end`
bounds for that.

```sql
CREATE OR REPLACE PROCEDURE azalea._migrate_linkup_analytics_batch(
    range_start timestamp,
    range_end   timestamp DEFAULT NULL,  -- NULL = current max in the source
    batch_size  interval DEFAULT '1 year'
)
LANGUAGE plpgsql
AS $$
DECLARE
    batch_start timestamp;
    batch_end   timestamp;
BEGIN
    IF range_end IS NULL THEN
        SELECT MAX(jobsdate) INTO range_end FROM azalea.linkup_analytics;
    END IF;

    SELECT COALESCE(MAX(jobsdate), range_start)
        INTO batch_start
        FROM azalea.linkup_analytics_new
        WHERE jobsdate > range_start AND jobsdate <= range_end;

    WHILE batch_start < range_end LOOP
        batch_end := LEAST(batch_start + batch_size, range_end);

        INSERT INTO azalea.linkup_analytics_new
        SELECT * FROM azalea.linkup_analytics
        WHERE jobsdate > batch_start AND jobsdate <= batch_end;

        RAISE NOTICE 'Copied (%, %]', batch_start, batch_end;
        COMMIT;
        batch_start := batch_end;
    END LOOP;
END;
$$;
```

`range_start` must be earlier than the true beginning of the table's
history (`2007-08-07`), not equal to it -- on a fresh start the procedure
seeds `batch_start := range_start` and the first batch filters `jobsdate >
batch_start`, so passing the real start date here would silently exclude
every row on that exact date. This is the same boundary bug `linkup_soc`'s
migration hit (142,965 rows on its first date went missing this way) --
`1900-01-01` here avoids it the same way.

```sql
CALL azalea._migrate_linkup_analytics_batch('1900-01-01');
```

`RAISE NOTICE` prints a line per year copied (~19 total), so you'll see
progress as it runs. If the session drops partway, re-run the same `CALL`
-- it resumes from `MAX(jobsdate)` already present in
`linkup_analytics_new`, not from the start.

## 3. Verify the copy

```sql
SELECT
  (SELECT count(*) FROM azalea.linkup_analytics)         AS src_rows,
  (SELECT count(*) FROM azalea.linkup_analytics_new)     AS sink_rows,
  (SELECT sum(jobsactive) FROM azalea.linkup_analytics)     AS src_sum,
  (SELECT sum(jobsactive) FROM azalea.linkup_analytics_new) AS sink_sum;
```

Don't proceed unless both pairs match exactly.

## 4. Build indexes

No need for `CONCURRENTLY` -- nothing is reading or writing
`linkup_analytics_new` at this point (the loader's still paused, the copy
is finished, and the table isn't renamed into place yet).

The partition column (`jobsdate`) already leads the original table's
primary key, so no schema change is needed to make the PK hypertable-legal
-- same situation `linkup_soc` was in.

These don't run inside a shared transaction -- each statement commits (or
fails) on its own, so a failure on one doesn't roll back an
already-finished build alongside it.

Built under temporary names, not their final ones -- `azalea.linkup_analytics`
(the old table) still owns `ix_linkup_analytics_blevel_jobsdate` and
`pk_linkup_analytics` at this point, and index/constraint names only need to
be unique per schema, not per table. Step 6 claims the real names once the
old table's are freed up.

```sql
\timing on

\echo 'Building ix_linkup_analytics_new_blevel_jobsdate...'
CREATE INDEX IF NOT EXISTS ix_linkup_analytics_new_blevel_jobsdate
    ON azalea.linkup_analytics_new (blevel, jobsdate);
```
```sql
\echo 'Building pk_linkup_analytics_new...'
ALTER TABLE azalea.linkup_analytics_new
    ADD CONSTRAINT pk_linkup_analytics_new PRIMARY KEY (jobsdate, bucketid, blevel);
```

## 5. Verify the indexes

```sql
SELECT indexrelname, indisvalid
FROM pg_stat_user_indexes JOIN pg_index USING (indexrelid)
WHERE relname = 'linkup_analytics_new';
```

Both rows must show `indisvalid = true` before proceeding.

## 6. Swap

Renames are metadata-only in Postgres, so this is fast regardless of table
size. Drop the old table's index and constraint first to free up their
names, then promote the new table's temporary-named ones (from step 4) to
those now-free names, then swap the tables themselves:

```sql
BEGIN;

ALTER TABLE azalea.linkup_analytics DROP CONSTRAINT pk_linkup_analytics;
DROP INDEX azalea.ix_linkup_analytics_blevel_jobsdate;

ALTER INDEX azalea.ix_linkup_analytics_new_blevel_jobsdate
    RENAME TO ix_linkup_analytics_blevel_jobsdate;
ALTER TABLE azalea.linkup_analytics_new
    RENAME CONSTRAINT pk_linkup_analytics_new TO pk_linkup_analytics;

ALTER TABLE azalea.linkup_analytics RENAME TO linkup_analytics_old;
ALTER TABLE azalea.linkup_analytics_new RENAME TO linkup_analytics;

COMMIT;
```

Resume the `active-jobs` step of the `linkup` workflow now.

## 7. Drop the old table

Once you're satisfied the new table is serving traffic correctly (give it a
few days), drop the renamed original and the helper procedure from step 2
as their own deliberate step:

```sql
DROP TABLE azalea.linkup_analytics_old;
DROP PROCEDURE azalea._migrate_linkup_analytics_batch(timestamp, timestamp, interval);
```

## Reverting

There's no automated downgrade. Reversing this requires the mirror image of
steps 1-6: create a new plain (non-hypertable) table matching
`linkup_analytics`'s original schema, run a reverse batched copy job (same
shape as step 2, copying out of the current hypertable-based
`azalea.linkup_analytics` into it), verify row counts match, then swap it
into place.
