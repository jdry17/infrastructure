# Convert azalea.ciq_fin_collection_data to a hypertable, with columnstore

`ciq_fin_collection_data` is 1.16B rows / 94GB (56GB heap, 37GB PK), measured
2026-10-07 after the point-in-time backfill of `ciq/financials/instances` and
`collections`. No companion migration: the end state matches `sequel` (same
columns, same PK).

Like `1_convert_linkup_soc_to_hypertable.md`, this copies into a new
hypertable and swaps it into place. Two differences:

- **Rows we no longer keep aren't copied.** Step 1 deletes YTD periods and
  superseded "no change" instances (see
  `datasets/loaders/ciq/financials/README.md`, "What we keep") from the small
  tables first; the copy then only brings across data for collections still
  in `ciq_fin_collection`.
- **Each chunk is compressed as soon as it's copied**, so the extra disk
  needed peaks at roughly one uncompressed chunk plus what's been compressed
  so far, rather than a second 94GB table.

Run each step directly against the database (e.g. via `psql`), in order.

**Before starting:**
- Leave the `ciq-financials` CronWorkflow suspended until step 7
  (`argo cron suspend ciq-financials -n main`; check with `argo cron list -n main`).
- Take a manual backup of the `azalea.ciq_fin_*` tables.
- Check the database volume has at least ~25GB free.

## Partitioning: by collection id

There's no time column, but `ciq_financial_collection_id` behaves like one:
CIQ hands out ids in increasing order. They ran 0 to ~2.1B from 2000 to 2021,
then wrapped round to -2,147,483,648, and are now near -1.867B. Every
collection filed in 2026 has an id between -1.911B and -1.867B, so all new
rows land at the top of the negative range and every other chunk, once
loaded, is never written to again -- what columnstore wants.

**Chunk interval: 50M ids.** Timescale aligns integer chunks to multiples of
the interval from 0, so this gives ~49 chunks. Rows aren't spread evenly
(from `pg_stats.histogram_bounds`, each 1% of rows is ~11.6M): the densest
chunks, e.g. 1.25B-1.30B, hold ~55M rows, the sparsest a few million.

**Columnstore settings:**
- **`segmentby = 'ciq_financial_collection_id'`, `orderby =
  'ciq_data_item_id'`.** Chosen so existing queries keep their speed. The
  website's financials report joins a company's collections to this table;
  on a plain table that's one PK lookup per collection. Ordinary B-tree
  indexes don't cover compressed rows (Tiger's docs: "Once chunks convert to
  the columnstore, regular B-tree indexes don't apply"), but a compressed
  chunk has its own index on the `segmentby` column, so a join can still
  look up each collection's batch. Measured on the 1.25B-1.30B chunk
  (44.6M rows), 2026-10-07:

  | Layout | Size | Website join, one company (960 collections, 15 items) | One item, every company |
  |---|---|---|---|
  | segment by collection, order by item | 15.9% | **26ms**: nested loop, one batch per collection | 1.0s: decompresses the whole chunk |
  | segment by item, order by collection | 14.0% | 1.1s: hash join decompressing the 15 items' every batch | fast |

  Segmenting by item would compress a little better and make one-item reads
  fast, but the report's join (and any like it) gets ~20x slower per chunk,
  so the website's queries would need rewriting. Segmenting by collection,
  one item across every company is ~1s per dense chunk, ~20s for the table
  -- still far faster than today, where there's no index on the item and
  it's a scan of the whole 94GB table. Each batch also records its first
  and last item id, so items found in only some kinds of collection skip
  the batches that can't hold them.
- **No columnstore policy or scheduled job: compress by hand when needed.**
  Ids are issued in the order CIQ creates collections (see TECH-600's
  notebook), but CIQ doesn't always publish them in that order: of the
  collections first fed in the year to 2026-10, 93% had ids in the top two
  chunks, but 3% landed in older negative chunks and 4% in positive ones --
  mostly a bulk publish of 2015-24 filings in Aug-Sep 2026. A universe
  expansion does the same: new companies' history comes with old ids. So
  rows will arrive in old, compressed chunks, which Timescale accepts,
  leaving that chunk partly uncompressed. A policy couldn't tidy those up
  anyway (an integer hypertable's policy measures age against one "now" id,
  and with ids wrapped round every positive chunk would count as in the
  future), and partly uncompressed chunks read correctly, so it's left to
  "Compressing by hand" below, run after a large backfill or every so often.

## 1. Delete instances we no longer keep

The rule matches `instances.py`'s filter: YTD periods (`ciq_period_type_id =
3`), and "no change from original" instances (`ciq_restatement_type_id = 4`)
unless they're their period's earliest. Collections left with no link to an
instance go too; their data is left behind in the old table and just not
copied in steps 4-5.

`ciq_fin_instance_to_collection` has no index on `ciq_financial_collection_id`,
so the orphaned collections are found with one anti-join rather than a
lookup per collection.

Every statement here should read each table once, with hash joins, rather
than look rows up one at a time through an index. Two things make sure the
planner chooses that: `work_mem` (10MB by default, too little to hash a few
million ids, so the planner may prefer millions of index lookups -- the
first attempt at this step was still on the links `DELETE` after 26
minutes, waiting on disk reads, most likely for that reason), and `ANALYZE` on the temp table, which otherwise has no statistics.
`SET LOCAL` lasts only until the `COMMIT`.

```sql
\timing on
BEGIN;
SET LOCAL work_mem = '256MB';

CREATE TEMP TABLE drop_instances ON COMMIT DROP AS
SELECT ciq_financial_instance_id
FROM (
    SELECT i.ciq_financial_instance_id, p.ciq_period_type_id, i.ciq_restatement_type_id,
           ROW_NUMBER() OVER (PARTITION BY i.ciq_financial_period_id
                              ORDER BY i.filing_date, i.ciq_financial_instance_id) AS rn
    FROM azalea.ciq_fin_instance i
    JOIN azalea.ciq_fin_period p USING (ciq_financial_period_id)
) x
WHERE ciq_period_type_id = 3 OR (ciq_restatement_type_id = 4 AND rn > 1);

ANALYZE drop_instances;

DELETE FROM azalea.ciq_fin_instance_to_collection
WHERE ciq_financial_instance_id IN (SELECT ciq_financial_instance_id FROM drop_instances);

DELETE FROM azalea.ciq_fin_instance
WHERE ciq_financial_instance_id IN (SELECT ciq_financial_instance_id FROM drop_instances);

DELETE FROM azalea.ciq_fin_period WHERE ciq_period_type_id = 3;

DELETE FROM azalea.ciq_fin_collection fc
WHERE NOT EXISTS (
    SELECT 1 FROM azalea.ciq_fin_instance_to_collection ic
    WHERE ic.ciq_financial_collection_id = fc.ciq_financial_collection_id
);

COMMIT;
```

Each statement prints its row count as it finishes (`SELECT n` for the temp
table: the instances to drop). To check the plan before a statement runs,
prefix it with `EXPLAIN`: the links and instances `DELETE`s should show a
`Hash Semi Join` or `Hash Join` over a `Seq Scan`, not a `Nested Loop`. For
a dry run, end with `ROLLBACK;` instead of `COMMIT;`.

Sanity check afterwards: no YTD periods
or instances are left, and no instance has a superseded "no change" version:

```sql
SELECT
  (SELECT count(*) FROM azalea.ciq_fin_period WHERE ciq_period_type_id = 3) AS ytd_periods,
  (SELECT count(*) FROM azalea.ciq_fin_instance i
     LEFT JOIN azalea.ciq_fin_period p USING (ciq_financial_period_id)
     WHERE p.ciq_financial_period_id IS NULL)                                 AS instances_without_period;
```

Both should be 0.

## 2. Create the hypertable

Created the way `7_convert_ciq_market_cap_to_hypertable.md` did, which adds
no columnstore policy, which is what's wanted here. Unlike `linkup_soc`, the
PK is created now rather than after the copy: a chunk can only be compressed with its constraints already in place, and
since the copy inserts in PK order, maintaining it costs little (appends to
the right edge of the index). It takes a temporary name, as the old table
still owns `pk_ciq_fin_collection_data` -- step 6 renames it.

```sql
CREATE TABLE azalea.ciq_fin_collection_data_new
    (LIKE azalea.ciq_fin_collection_data INCLUDING DEFAULTS EXCLUDING INDEXES);

SELECT create_hypertable(
    'azalea.ciq_fin_collection_data_new',
    by_range('ciq_financial_collection_id', 50000000),
    create_default_indexes => false
);

ALTER TABLE azalea.ciq_fin_collection_data_new
    ADD CONSTRAINT pk_ciq_fin_collection_data_new
    PRIMARY KEY (ciq_financial_collection_id, ciq_data_item_id);

ALTER TABLE azalea.ciq_fin_collection_data_new SET (
    timescaledb.enable_columnstore = true,
    timescaledb.segmentby = 'ciq_financial_collection_id',
    timescaledb.orderby = 'ciq_data_item_id'
);
```

Check no policy was created (should return no rows); if one was, remove it
with `CALL remove_columnstore_policy('azalea.ciq_fin_collection_data_new',
if_exists => true);`:

```sql
SELECT job_id, proc_name FROM timescaledb_information.jobs
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'ciq_fin_collection_data_new';
```

## 3. Create the copy procedure

Copies one 50M-id chunk per iteration in a single `INSERT ... SELECT`, commits,
then compresses that chunk -- except the top two (ending within 50M of the
newest id). Collections filed in 2026 have ids anywhere from -1.911B to
-1.867B, i.e. in both of them, and the loader still writes to both. They're
compressed by hand later, once ids have moved past them (see "Compressing by
hand").

Resumable: each chunk's `INSERT` is one atomic statement, so a chunk with any
rows in `_new` was copied whole and is skipped (and compressed, if it isn't
already). If a session drops, just re-run its `CALL`.

```sql
CREATE OR REPLACE PROCEDURE azalea._migrate_ciq_fin_collection_data(
    range_start bigint,  -- inclusive, a multiple of the chunk interval
    range_end   bigint   -- exclusive
)
LANGUAGE plpgsql
AS $$
DECLARE
    interval_ bigint := 50000000;
    newest    integer;
    lo        bigint;
    hi        bigint;
    chunk     regclass;
    n         bigint;
BEGIN
    SELECT max(ciq_financial_collection_id) INTO newest
    FROM azalea.ciq_fin_collection WHERE ciq_financial_collection_id < 0;

    lo := range_start;
    WHILE lo < range_end LOOP
        hi := LEAST(lo + interval_, range_end);

        IF NOT EXISTS (SELECT 1 FROM azalea.ciq_fin_collection_data_new
                       WHERE ciq_financial_collection_id >= lo
                         AND ciq_financial_collection_id < hi) THEN
            INSERT INTO azalea.ciq_fin_collection_data_new
            SELECT d.* FROM azalea.ciq_fin_collection_data d
            WHERE d.ciq_financial_collection_id >= lo
              AND d.ciq_financial_collection_id < hi
              AND EXISTS (SELECT 1 FROM azalea.ciq_fin_collection c
                          WHERE c.ciq_financial_collection_id = d.ciq_financial_collection_id)
            ORDER BY d.ciq_financial_collection_id, d.ciq_data_item_id;
            GET DIAGNOSTICS n = ROW_COUNT;
            RAISE NOTICE 'Copied [%, %): % rows', lo, hi, n;
            COMMIT;
        END IF;

        SELECT format('%I.%I', chunk_schema, chunk_name)::regclass INTO chunk
        FROM timescaledb_information.chunks
        WHERE hypertable_schema = 'azalea'
          AND hypertable_name = 'ciq_fin_collection_data_new'
          -- overlap rather than containment: the lowest chunk's range is
          -- clipped at the int minimum, -2147483648, above lo
          AND range_start_integer < hi AND range_end_integer > lo
          AND NOT is_compressed;

        -- positive ids stopped being handed out in 2024, so those chunks
        -- are done; negative ones are, once 50M below the newest
        IF chunk IS NOT NULL AND (lo >= 0 OR hi <= newest - interval_) THEN
            CALL convert_to_columnstore(chunk);
            RAISE NOTICE 'Compressed [%, %)', lo, hi;
            COMMIT;
        END IF;

        lo := hi;
    END LOOP;
END;
$$;
```

## 4. Test on one chunk

1.25B-1.30B is one of the densest chunks (~55M rows), so it shows both the
time per chunk and the compression ratio.

Raise `work_mem` for the session first: each chunk's copy sorts its rows
(`ORDER BY`), which at the default 10MB spills GBs to disk. Use plain `SET`,
not `SET LOCAL` as in step 1: the procedure commits after every chunk, and
`SET` lasts until you disconnect. Check with `SHOW work_mem;`.

```sql
\timing on
SET work_mem = '256MB';
CALL azalea._migrate_ciq_fin_collection_data(1250000000, 1300000000);

SELECT chunk_name,
       pg_size_pretty(before_compression_total_bytes) AS before,
       pg_size_pretty(after_compression_total_bytes)  AS after,
       round(100.0 * after_compression_total_bytes / before_compression_total_bytes, 1) AS pct
FROM chunk_columnstore_stats('azalea.ciq_fin_collection_data_new')
WHERE after_compression_total_bytes IS NOT NULL;
```

Then time both kinds of read against the chunk, using its 15 most common
items and a company with many collections in it:

```sql
SELECT array_agg(ciq_data_item_id) AS items, (array_agg(ciq_data_item_id))[1] AS item
FROM (SELECT ciq_data_item_id FROM azalea.ciq_fin_collection_data_new
      GROUP BY 1 ORDER BY count(*) DESC LIMIT 15) x \gset

SELECT p.ciq_company_id AS company
FROM azalea.ciq_fin_collection fc
JOIN azalea.ciq_fin_instance i USING (ciq_financial_instance_id)
JOIN azalea.ciq_fin_period p USING (ciq_financial_period_id)
WHERE fc.ciq_financial_collection_id >= 1250000000
  AND fc.ciq_financial_collection_id < 1300000000
GROUP BY 1 ORDER BY count(*) DESC LIMIT 1 \gset

-- many items for one company
EXPLAIN (ANALYZE, BUFFERS)
SELECT d.*
FROM azalea.ciq_fin_period p
JOIN azalea.ciq_fin_instance i USING (ciq_financial_period_id)
JOIN azalea.ciq_fin_instance_to_collection ic USING (ciq_financial_instance_id)
JOIN azalea.ciq_fin_collection_data_new d USING (ciq_financial_collection_id)
WHERE p.ciq_company_id = :company
  AND d.ciq_data_item_id = ANY(:'items'::int[]);

-- one item across every company in the chunk
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*), avg(data_item_value)
FROM azalea.ciq_fin_collection_data_new
WHERE ciq_data_item_id = :item;
```

The join should be a `Nested Loop` whose `ColumnarScan` runs once per
collection (`loops=` ~960) through the compressed chunk's
`..._ciq_financial_collection_id___idx`, in tens of milliseconds; the
one-item read ~1s. (`\pset pager off` first, if psql's pager hides the
plan.)

If compression is poor or a read slow, undo with `CALL
convert_to_rowstore(<chunk>);`, change the settings in step 2 and re-test
with `CALL convert_to_columnstore(<chunk>);`; the copied rows can stay.

## 5. Copy the rest

One session over the whole range. The instance has 1 vCPU, so parallel
sessions would mostly compete for it (and for disk) rather than speed
anything up. The 1.25B-1.30B chunk from step 4 is skipped as already done.
Step 4's chunk (44.6M rows) took 3.6 minutes; the rest is ~21x that, so
expect ~75 minutes. Run it outside the nightly jobs (from 01:10).

```sql
\timing on
SET work_mem = '256MB';
CALL azalea._migrate_ciq_fin_collection_data(-2150000000, 2150000000);
```

If it's interrupted, re-run the same `CALL`: it skips chunks already copied
and compresses any it hadn't got to. Then verify. The counts must match
exactly (the source count takes a few minutes):

```sql
SELECT
  (SELECT count(*) FROM azalea.ciq_fin_collection_data d
   WHERE EXISTS (SELECT 1 FROM azalea.ciq_fin_collection c
                 WHERE c.ciq_financial_collection_id = d.ciq_financial_collection_id)) AS src_rows,
  (SELECT count(*) FROM azalea.ciq_fin_collection_data_new)                           AS sink_rows;

SELECT count(*) FILTER (WHERE is_compressed) AS compressed, count(*) AS total
FROM timescaledb_information.chunks
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'ciq_fin_collection_data_new';
```

Every chunk but the top two in the negative range (-1.95B to -1.85B, still
written to) should be compressed.

## 6. Swap

```sql
BEGIN;

ALTER TABLE azalea.ciq_fin_collection_data DROP CONSTRAINT pk_ciq_fin_collection_data;
ALTER TABLE azalea.ciq_fin_collection_data_new
    RENAME CONSTRAINT pk_ciq_fin_collection_data_new TO pk_ciq_fin_collection_data;

ALTER TABLE azalea.ciq_fin_collection_data RENAME TO ciq_fin_collection_data_old;
ALTER TABLE azalea.ciq_fin_collection_data_new RENAME TO ciq_fin_collection_data;

COMMIT;
```

## 7. Resume the loader

`argo cron resume ciq-financials -n main`. Its first run writes into the
newest chunk, which is still rowstore.

Check the website's financials report still loads quickly for a company with
a long history; its query (`website/server/routes/reports/financials.js`)
reads collections by id, like step 4's single-company read.

## 8. Drop the old table

After a few days of the report and loader working normally:

```sql
DROP TABLE azalea.ciq_fin_collection_data_old;
DROP PROCEDURE azalea._migrate_ciq_fin_collection_data(bigint, bigint);
```

The space comes back once it's dropped. The deletes in step 1 leave dead
rows in the small tables; autovacuum reuses that space.

## Afterwards

- Ids are 50M per year or so and there are ~1.87B left before they reach 0
  -- decades away. Roughly once a year a new chunk starts taking the newest
  ids, leaving the one below it done with; "Compressing by hand" compresses
  it.
- New collections can still land in older, compressed chunks (see the
  columnstore settings above). Timescale writes them into an uncompressed
  part of the chunk, where they stay until compressed by hand. Inserts there
  are slower than into rowstore, which a large universe expansion will
  notice.
- A reload that re-writes old collections would write into compressed
  chunks. That works, just slower; `collections.py` skips collections
  already loaded, so its normal runs never do.

## Compressing by hand

Nothing compresses this table automatically. Run this after a large
backfill (e.g. a universe expansion), or once a year or so. It compresses
every chunk except the top two -- those ending within 50M of the newest id,
still written to -- that isn't fully compressed: uncompressed, or compressed
with rows written since (`_timescaledb_functions.chunk_status` bit 8,
"partial"). Each chunk commits as it goes, so it can be stopped and re-run.

```sql
DO $$
DECLARE
    newest integer;
    c      record;
BEGIN
    SELECT max(ciq_financial_collection_id) INTO newest
    FROM azalea.ciq_fin_collection WHERE ciq_financial_collection_id < 0;

    FOR c IN
        SELECT format('%I.%I', chunk_schema, chunk_name)::regclass AS chunk,
               range_start_integer AS lo, range_end_integer AS hi
        FROM timescaledb_information.chunks
        WHERE hypertable_schema = 'azalea' AND hypertable_name = 'ciq_fin_collection_data'
        ORDER BY range_start_integer
    LOOP
        -- status bit 1 = compressed, 8 = partial
        IF (c.lo >= 0 OR c.hi <= newest - 50000000)
           AND _timescaledb_functions.chunk_status(c.chunk) & 9 <> 1 THEN
            CALL convert_to_columnstore(c.chunk, recompress => true);
            RAISE NOTICE 'Compressed %', c.chunk;
            COMMIT;
        END IF;
    END LOOP;
END;
$$;
```

To see each chunk's state first:

```sql
SELECT chunk_name, range_start_integer, range_end_integer,
       _timescaledb_functions.chunk_status_text(format('%I.%I', chunk_schema, chunk_name)::regclass) AS status
FROM timescaledb_information.chunks
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'ciq_fin_collection_data'
ORDER BY range_start_integer;
```

## Reverting

Before step 8, swap back: rename the tables (and PK constraints) the other
way round and drop the hypertable. After it, decompress every chunk
(`SELECT decompress_chunk(c, if_compressed => true) FROM
show_chunks('azalea.ciq_fin_collection_data') c;`) and, if a plain table is
needed, reverse-copy as in `1_convert_linkup_soc_to_hypertable.md`.
