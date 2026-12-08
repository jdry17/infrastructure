# Convert azalea.linkup_soc to a hypertable

Companion to `100_convert_linkup_soc_to_hypertable.py`, which is deliberately empty. This
table is 709.5M rows / 73GB on a Tiger Cloud instance (16GB RAM, ~4 vCPUs) --
too big to migrate in a single automated step, so this is a manual runbook
instead.

Run each step below directly against the database (e.g. via `psql`), in
order, during a low-traffic maintenance window. Keep sessions alive
throughout -- if one drops, just re-run its current step; steps 2 and 4 are
written to resume rather than restart.

**Before starting:**
- Pause the linkup/soc loader (see `infrastructure/ansible/k8s/argo/workflows/data/linkup.yml`)
  and leave it paused until step 6 completes.
- Take a manual backup of `azalea.linkup_soc`.

## 1. Create the empty hypertable shell

No indexes yet -- building them once after the data is loaded is much
cheaper than maintaining them through every batch insert in step 2.

`tsdb.columnstore` defaults to `true` if omitted, which silently creates an
automatic compression policy (`compress_after` = the chunk interval,
checked daily) -- not something we've decided to do here, so it's set to
`false` explicitly below. If you're reading this after already running the
statement without it: check first whether it's actually compressed anything
yet (`SELECT count(*) FILTER (WHERE is_compressed) FROM
timescaledb_information.chunks WHERE hypertable_name = 'linkup_soc_new'`) --
if it's still 0, just run `CALL remove_columnstore_policy('azalea.linkup_soc_new',
if_exists => true);` and continue; nothing needs to be redone.

```sql
CREATE TABLE azalea.linkup_soc_new
    (LIKE azalea.linkup_soc INCLUDING DEFAULTS EXCLUDING INDEXES)
WITH (
    tsdb.hypertable,
    tsdb.partition_column = 'thrudate',
    tsdb.chunk_interval = '7 days',
    tsdb.create_default_indexes = false,
    tsdb.columnstore = false
);
```

## 2. Batched, resumable, parallel data copy

Copies forward in fixed 7-day windows within an assigned date range,
committing after each one. Resumable per range: if a session drops, just
re-run its `CALL` -- it picks up from `MAX(thrudate)` already present in
`linkup_soc_new` *within that range* rather than restarting.

This instance has ~4 vCPUs, so the copy is split into 4 sessions running
concurrently, each handling a disjoint quarter of the history. The
boundaries below aren't equal-time quarters -- row density has grown over
the years, so equal time ranges would badly unbalance the workers. They're
instead taken from `pg_stats.histogram_bounds` on `linkup_soc.thrudate`
(an equi-depth histogram, cheap to read, no table scan needed), so each
range covers roughly the same number of rows.

First, create the procedure (once):

```sql
CREATE OR REPLACE PROCEDURE azalea._migrate_linkup_soc_batch(
    range_start timestamp,
    range_end   timestamp DEFAULT NULL,  -- NULL = current max in the source
    batch_size  interval DEFAULT '7 days'
)
LANGUAGE plpgsql
AS $$
DECLARE
    batch_start timestamp;
    batch_end   timestamp;
BEGIN
    IF range_end IS NULL THEN
        SELECT MAX(thrudate) INTO range_end FROM azalea.linkup_soc;
    END IF;

    SELECT COALESCE(MAX(thrudate), range_start)
        INTO batch_start
        FROM azalea.linkup_soc_new
        WHERE thrudate > range_start AND thrudate <= range_end;

    WHILE batch_start < range_end LOOP
        batch_end := LEAST(batch_start + batch_size, range_end);

        INSERT INTO azalea.linkup_soc_new
        SELECT * FROM azalea.linkup_soc
        WHERE thrudate > batch_start AND thrudate <= batch_end;

        RAISE NOTICE 'Copied (%, %]', batch_start, batch_end;
        COMMIT;
        batch_start := batch_end;
    END LOOP;
END;
$$;
```

Then, in **4 separate concurrent sessions**, one `CALL` each:

The first range's `range_start` must be earlier than the true beginning of
the table's history, not equal to it -- on a fresh start the procedure seeds
`batch_start := range_start` and the first batch filters `thrudate >
batch_start`, so passing the real start date here would silently exclude
every row on that exact date (this bit us: 142,965 rows with `thrudate =
'2017-01-01'` went missing this way). The other three ranges are correct as
written -- their start values are hand-off points already covered
inclusively (`<=`) by the previous range's last batch, so they're supposed
to be exclusive.

```sql
CALL azalea._migrate_linkup_soc_batch('1900-01-01', '2019-07-11');
```
```sql
CALL azalea._migrate_linkup_soc_batch('2019-07-11', '2021-12-24');
```
```sql
CALL azalea._migrate_linkup_soc_batch('2021-12-24', '2024-02-07');
```
```sql
CALL azalea._migrate_linkup_soc_batch('2024-02-07');
```

(The last range's `range_end` is left `NULL`, so it copies up to whatever
`MAX(thrudate)` is in the source at the moment it runs, rather than a
boundary computed ahead of time.)

Wait for all four `CALL`s to finish before continuing to step 3.

The `(batch_start, batch_end]` range is deliberate (`>` on the left, `<=` on
the right): resuming re-seeds `batch_start` from `MAX(thrudate)` already
copied within the range, so a strict `>` there avoids re-copying (and
duplicating) whichever rows landed exactly on the previous run's boundary.

Many rows share the same `thrudate` (every company/soc_code for a given day
does) -- resuming from `MAX(thrudate)` is only safe because each batch is a
*single* `INSERT ... SELECT` covering its whole date range. That statement is
atomic: either every row in `(batch_start, batch_end]` is inserted, or (on a
dropped connection mid-statement) none are, and the `COMMIT` only happens
after it fully succeeds. So a given `thrudate` value is always entirely
inside one batch and either fully present or fully absent -- never partially
copied. Don't split a batch's copy into multiple statements (e.g. looping
per company or per soc_code within a date range); that would break this
guarantee. The same reasoning is why the 4 sessions are safe running
concurrently: their ranges are disjoint (map to disjoint hypertable chunks),
so there's no overlap for two sessions to race on.

## 3. Verify the copy

```sql
SELECT
  (SELECT count(*) FROM azalea.linkup_soc)     AS src_rows,
  (SELECT count(*) FROM azalea.linkup_soc_new) AS sink_rows,
  (SELECT sum(count) FROM azalea.linkup_soc)     AS src_sum,
  (SELECT sum(count) FROM azalea.linkup_soc_new) AS sink_sum;
```

Don't proceed unless both pairs match exactly.

## 4. Build indexes

No need for `CONCURRENTLY` here -- that only exists to avoid blocking reads
and writes while the index builds, and nothing is reading or writing
`linkup_soc_new` at this point (the loader's still paused, step 2's copy is
already finished, and the table isn't renamed into place yet so nothing in
production queries it). A plain build is faster (one pass instead of two)
and fails cleanly instead of risking an `INVALID` index needing cleanup.

Hypertables don't support `ADD CONSTRAINT ... PRIMARY KEY USING INDEX`
(confirmed the hard way: `ERROR: hypertables do not support adding a
constraint using an existing index`) -- there's no cheaper two-step way to
promote a pre-built unique index into a PK here. `ADD CONSTRAINT ...
PRIMARY KEY (cols)` builds its own backing index directly; that's the only
option, so there's no separate unique-index-then-promote step.

These don't run inside a shared transaction -- each statement commits (or
fails) on its own. Wrapping them together cost us 18 minutes once already:
a failure on a later statement rolled back an already-finished index build
along with it. Run them one at a time.

Building these against a 503-chunk hypertable could take a while (migration
99 took 26+ minutes to build just the smaller of these two indexes, on
weaker hardware, against a plain table) -- `\timing on` plus an `\echo`
before each statement gives milestone progress: psql streams output as each
statement finishes rather than buffering until the whole script ends, so
you'll see each index's completion and duration before the next one starts.
For finer-grained progress *during* a single build, check
`pg_stat_progress_create_index` from a separate session.

These are built under temporary names, not their final ones. Index and
constraint names only need to be unique within a *schema*, not per table --
and `azalea.linkup_soc` (the old table, still very much in place at this
point) already owns `ix_linkup_soc_company_id_thrudate` and `pk_linkup_soc`.
Trying to reuse those names now would either silently no-op (`IF NOT EXISTS`
on the index -- Postgres sees the name taken by the *old* table's index and
skips creating anything at all, leaving `linkup_soc_new` with no index and
no error to notice) or fail outright (`ADD CONSTRAINT` has no such guard).
Step 6 claims the real names once the old table's are freed up.

```sql
\timing on

\echo 'Building ix_linkup_soc_new_company_id_thrudate...'
CREATE INDEX IF NOT EXISTS ix_linkup_soc_new_company_id_thrudate
    ON azalea.linkup_soc_new (company_id, thrudate);
```
```sql
\echo 'Building pk_linkup_soc_new...'
ALTER TABLE azalea.linkup_soc_new
    ADD CONSTRAINT pk_linkup_soc_new PRIMARY KEY (thrudate, company_id, soc_code);
```

Both get their real, final names in step 6.

## 5. Verify the indexes

```sql
SELECT indexrelname, indisvalid
FROM pg_stat_user_indexes JOIN pg_index USING (indexrelid)
WHERE relname = 'linkup_soc_new';
```

Both rows must show `indisvalid = true` before proceeding.

## 6. Swap

Renames are metadata-only in Postgres, so this is fast regardless of table
size -- that includes dropping the old table's index/constraint below: at
this point step 3 has already verified the data, so the old table is being
kept purely as a safety net, not for being queried under its own indexes.

Drop the old table's index and constraint first to free up their names,
then promote the new table's temporary-named ones (from step 4) to those
now-free names, then swap the tables themselves:

```sql
BEGIN;

ALTER TABLE azalea.linkup_soc DROP CONSTRAINT pk_linkup_soc;
DROP INDEX azalea.ix_linkup_soc_company_id_thrudate;

ALTER INDEX azalea.ix_linkup_soc_new_company_id_thrudate
    RENAME TO ix_linkup_soc_company_id_thrudate;
ALTER TABLE azalea.linkup_soc_new RENAME CONSTRAINT pk_linkup_soc_new TO pk_linkup_soc;

ALTER TABLE azalea.linkup_soc RENAME TO linkup_soc_old;
ALTER TABLE azalea.linkup_soc_new RENAME TO linkup_soc;

COMMIT;
```

Resume the linkup/soc loader now.

## 7. Drop the old table

Once you're satisfied the new table is serving traffic correctly (give it a
few days), drop the renamed original and the helper procedure from step 2
as their own deliberate step:

```sql
DROP TABLE azalea.linkup_soc_old;
DROP PROCEDURE azalea._migrate_linkup_soc_batch(timestamp, timestamp, interval);
```

## Reverting

There's no automated downgrade. Reversing this requires the mirror image of
steps 1-6: create a new plain (non-hypertable) table matching
`linkup_soc`'s original schema, run a reverse batched copy job (same shape
as step 2, copying out of the current hypertable-based `azalea.linkup_soc`
into it), verify row counts match, then swap it into place. Not written out
here since, like the forward copy, it needs a human watching it run.
