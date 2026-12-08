# Convert azalea.reddit_mentions to a hypertable, with columnstore

149GB / ~174M rows (2026-09-27). Copy into a new hypertable, swap it in,
then compress. No companion migration: the end state matches `sequel`.

- **Chunk interval 30 days** (~81 chunks, ~2.5M rows / ~200MB of index
  each -- within 25% of `shared_buffers`, like `ciq_market_cap`).
- **Copy by heap block range (`ctid`), not by time**: the table isn't in
  time order and has no `created_utc`-leading index, so time windows would
  each scan the full heap. Block ranges read it once.

**Before starting:**
- `argo cron suspend reddit -n main`, and check nothing is running
  (`argo list -n main --running`).
- ~150GB free disk: both copies exist until step 9.

## 1. Create the empty hypertable

```sql
CREATE TABLE azalea.reddit_mentions_new
    (LIKE azalea.reddit_mentions INCLUDING DEFAULTS EXCLUDING INDEXES)
WITH (
    tsdb.hypertable,
    tsdb.partition_column = 'created_utc',
    tsdb.chunk_interval = '30 days',
    tsdb.create_default_indexes = false,
    tsdb.columnstore = false
);
```

The `timestamp without time zone` warning is expected.

## 2. Copy (resumable, single session)

One session: the instance has 1 vCPU / 4GB, so parallel sessions would only
contend. Each batch commits with a row in a progress table, so a re-run
skips finished batches -- **resume by re-running the same `CALL`**. Run it
from somewhere that stays up (e.g. `tmux`); a dropped connection cancels
the in-flight batch, nothing more.

```sql
CREATE TABLE azalea._reddit_mentions_copy_progress (
    block_start bigint PRIMARY KEY,
    copied_rows bigint NOT NULL
);

CREATE OR REPLACE PROCEDURE azalea._migrate_reddit_mentions_batch(
    range_start  bigint,
    range_end    bigint DEFAULT NULL,   -- NULL = end of heap
    batch_blocks bigint DEFAULT 131072  -- 1GB of heap
)
LANGUAGE plpgsql
AS $$
DECLARE
    batch_start bigint := range_start;
    batch_end   bigint;
    n           bigint;
BEGIN
    IF range_end IS NULL THEN
        range_end := pg_relation_size('azalea.reddit_mentions')
                     / current_setting('block_size')::bigint;
    END IF;

    WHILE batch_start < range_end LOOP
        batch_end := LEAST(batch_start + batch_blocks, range_end);

        IF NOT EXISTS (SELECT 1 FROM azalea._reddit_mentions_copy_progress
                       WHERE block_start = batch_start) THEN
            INSERT INTO azalea.reddit_mentions_new
            SELECT * FROM azalea.reddit_mentions
            WHERE ctid >= format('(%s,0)', batch_start)::tid
              AND ctid <  format('(%s,0)', batch_end)::tid;
            GET DIAGNOSTICS n = ROW_COUNT;

            INSERT INTO azalea._reddit_mentions_copy_progress VALUES (batch_start, n);
            RAISE NOTICE 'Copied blocks [%, %): % rows', batch_start, batch_end, n;
            COMMIT;
        END IF;

        batch_start := batch_end;
    END LOOP;
END;
$$;
```

```sql
CALL azalea._migrate_reddit_mentions_batch(0);
```

Progress, from another session: `SELECT count(*), sum(copied_rows) FROM
azalea._reddit_mentions_copy_progress;` (~123 batches in total).

## 3. Verify the copy

No missing batches (expect 0 rows):

```sql
SELECT g FROM generate_series(
    0, pg_relation_size('azalea.reddit_mentions') / current_setting('block_size')::bigint - 1, 131072) g
LEFT JOIN azalea._reddit_mentions_copy_progress p ON p.block_start = g
WHERE p.block_start IS NULL;
```

Counts match (all three row counts equal, both sums equal). One full scan
per table, so this takes about as long as the copy:

```sql
SELECT 'src' AS t, count(*), sum(score::bigint) FROM azalea.reddit_mentions
UNION ALL
SELECT 'sink', count(*), sum(score::bigint) FROM azalea.reddit_mentions_new
UNION ALL
SELECT 'logged', sum(copied_rows), NULL FROM azalea._reddit_mentions_copy_progress;
```

## 4. Build the index

Temporary name, since the old table still owns the real one. Run it on its
own, outside any transaction.

```sql
\timing on
CREATE INDEX ix_reddit_mentions_new_subreddit_keyword_created_utc
    ON azalea.reddit_mentions_new (subreddit, keyword, created_utc)
    INCLUDE (kind, id);
```

Progress: `pg_stat_progress_create_index` from another session.

## 5. Check the index and grants, then analyze

```sql
SELECT indexrelname, indisvalid
FROM pg_stat_user_indexes JOIN pg_index USING (indexrelid)
WHERE relname = 'reddit_mentions_new';            -- indisvalid = true

SELECT relname, relacl FROM pg_class
WHERE oid IN ('azalea.reddit_mentions'::regclass,
              'azalea.reddit_mentions_new'::regclass);  -- same ACL on both
```

If `azalea=arwd` is missing: `GRANT SELECT, INSERT, UPDATE, DELETE ON
azalea.reddit_mentions_new TO azalea;`

```sql
ANALYZE azalea.reddit_mentions_new;
```

## 6. Swap

```sql
BEGIN;
DROP INDEX azalea.ix_reddit_mentions_subreddit_keyword_created_utc;
ALTER INDEX azalea.ix_reddit_mentions_new_subreddit_keyword_created_utc
    RENAME TO ix_reddit_mentions_subreddit_keyword_created_utc;
ALTER TABLE azalea.reddit_mentions RENAME TO reddit_mentions_old;
ALTER TABLE azalea.reddit_mentions_new RENAME TO reddit_mentions;
COMMIT;
```

Then `argo cron resume reddit -n main`, and check `alembic autogenerate`
suggests no changes.

## 7. Configure columnstore and test one chunk

`segmentby = 'subreddit'`, not `'subreddit, keyword'`: with ~16k+ keys,
many have only a few rows per chunk, and batches that small compress text
poorly. With `keyword` leading `orderby`, each batch's min/max metadata
covers a narrow keyword range, so the loaders' `(subreddit, keyword)`
filters still skip nearly every batch they don't need. Measure one chunk
before committing to it.

```sql
ALTER TABLE azalea.reddit_mentions SET (
    timescaledb.enable_columnstore = true,
    timescaledb.segmentby = 'subreddit',
    timescaledb.orderby = 'keyword, created_utc'
);

SELECT c FROM show_chunks('azalea.reddit_mentions',
    newer_than => '2024-06-01'::timestamp, older_than => '2024-08-01'::timestamp) c LIMIT 1;

CALL convert_to_columnstore('<chunk from above>');

SELECT chunk_name,
       pg_size_pretty(before_compression_total_bytes) AS before,
       pg_size_pretty(after_compression_total_bytes)  AS after,
       round(100.0 * after_compression_total_bytes / before_compression_total_bytes, 1) AS pct
FROM chunk_columnstore_stats('azalea.reddit_mentions')
WHERE after_compression_total_bytes IS NOT NULL;
```

The estimate is ~25-35% of the original size. If it's much worse, undo with
`CALL convert_to_rowstore('<chunk>');`, then change the settings and
re-test. Changing the chunk interval instead (e.g. to 90 days) needs a
fresh copy, so decide that before step 1 if in doubt.

Also check the sentiment loader's read (`data_fn` in
`datasets/loaders/reddit/sentiment/main.py`) is still acceptably fast
against the compressed chunk: `EXPLAIN ANALYZE` it for a heavy key over
that chunk's window.

## 8. Add the policy

`after => 90 days`: a Pushshift month lands at an irregular lag, and
`reddit/mentions` then writes it, so this keeps chunks in rowstore until
they're very likely loaded. Writes to compressed chunks still work, just
more slowly.

```sql
CALL add_columnstore_policy('azalea.reddit_mentions', after => INTERVAL '90 days');
```

It runs immediately. Check it has finished (re-run failures with `CALL
run_job(<job_id>)`, which skips chunks already converted):

```sql
SELECT j.job_id, js.last_run_status, js.last_run_duration
FROM timescaledb_information.jobs j
JOIN timescaledb_information.job_stats js USING (job_id)
WHERE j.hypertable_schema = 'azalea' AND j.hypertable_name = 'reddit_mentions';

SELECT pg_size_pretty(before_compression_total_bytes) AS before,
       pg_size_pretty(after_compression_total_bytes)  AS after
FROM hypertable_columnstore_stats('azalea.reddit_mentions');
```

## 9. Drop the old table

After a few days, ideally including a monthly `mentions` load:

```sql
DROP TABLE azalea.reddit_mentions_old;
DROP PROCEDURE azalea._migrate_reddit_mentions_batch(bigint, bigint, bigint);
DROP TABLE azalea._reddit_mentions_copy_progress;
```

## Reverting

- **Columnstore:** `CALL remove_columnstore_policy('azalea.reddit_mentions',
  if_exists => true);` then `SELECT decompress_chunk(c, if_compressed =>
  true) FROM show_chunks('azalea.reddit_mentions') c;`
- **Swap, before step 9:** reverse step 6's renames and rebuild the old
  table's index with `CREATE INDEX CONCURRENTLY`.
- **Swap, after step 9:** copy back out into a plain table (by
  `created_utc` window, which chunks make cheap), verify counts, then swap.
