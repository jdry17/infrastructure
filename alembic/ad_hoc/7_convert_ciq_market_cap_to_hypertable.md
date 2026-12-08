# Convert azalea.ciq_market_cap to a hypertable, with columnstore

Companion to `124_added_ciq_market_cap_table.py`, which creates
`azalea.ciq_market_cap` as a plain table. Unlike `linkup_soc` and
`linkup_analytics`, this table is converted while still **empty** -- before
the `ciq/market_cap` loader's first backfill -- so there's no batched copy,
no index rebuild and no swap: `create_hypertable` converts it in place.

It's also the first hypertable here with columnstore (compression) enabled.

Run each step below directly against the database (e.g. via `psql`), in
order.

**Before starting:**
- Check the table is still empty (`SELECT count(*) FROM
  azalea.ciq_market_cap` is 0). If the loader has already written to it,
  this runbook doesn't apply as written -- `create_hypertable` would need
  `migrate_data => true`, which locks the table for the whole copy.
- Make sure the `market-cap` step of the `ciq` Argo workflow
  (`infrastructure/ansible/k8s/argo/workflows/data/ciq.yml`) doesn't run
  until step 3.

## Chunk interval: 1 year

Sized from S&P's own row counts for our companies (`ciqMarketCap` filtered
to `stocks_v2.ciq_company_id`), measured 2026-09-18:

- ~3.3-4.2M rows/year from 2000 onwards, ~101M rows in total. Only ~9-12k
  of our ~22.6k companies have market cap in any given year.
- ~350 rows per company per year: S&P carry values forward over non-trading
  days, weekends included.
- ~145 bytes/row in rowstore, heap plus both indexes (estimated from the
  column widths; for comparison `ciq_prices`, which has more columns and a
  wider covering index, is 262) -- so ~500MB/year uncompressed, ~15GB for
  the full history.

Two things pull the interval in opposite directions:

- **Columnstore wants long chunks.** Compressed data is stored in batches of
  up to 1000 rows per `segmentby` value (here, per company) per chunk, and
  compresses poorly when those batches are small -- Timescale suggest at
  least ~100 rows per segment per chunk. At 90 days a company only has ~90
  rows per chunk; at 1 year, ~350.
- **The indexes of the chunk being ingested should fit in memory.** Tiger
  Data's sizing guidance
  (https://www.tigerdata.com/docs/learn/hypertables/sizing-hypertable-chunks)
  is that they fit within 25% of `shared_buffers` -- 256MB on this
  instance (`shared_buffers` = 1GB). The PK costs ~31 bytes/row and the
  covering index ~40-50 (it leads with `ciq_company_id`, so inserts land
  mid-index and leave its pages less full), so a 1-year chunk's indexes
  peak at ~250-290MB shortly before the year rolls over -- at the budget.
  3-year chunks (~1000 rows per segment, ideal for compression) would reach
  ~750-870MB.

That rule exists for heavy ingest -- the guide's examples are 2-10GB of
index growth *per day* -- where an index that doesn't fit is flushed and
re-read on every write. This table takes ~9k rows/day, and the loader
re-writes a 7-day window (~60k rows) nightly, so being at the budget rather
than under it costs nothing in practice; only the one-off backfill is heavy.
1 year is the best-compressing interval that stays within it -- ~27 chunks
for the full history, the same interval `linkup_analytics` uses. 6 months
would sit comfortably under the budget, at ~175 rows per segment. Reading a single
company's whole history (the risk model's access pattern) then decompresses
one small batch per chunk, since `segmentby` lets each chunk skip every
other company without decompressing it.

## 1. Convert to a hypertable

The table is empty, so this is instant and needs no `migrate_data`.

`create_default_indexes => false`: the PK `(pricing_date, ciq_company_id)`
already leads with the partitioning column, so Timescale's own default index
on `pricing_date` would be redundant -- same reasoning as
`72_convert_dataset_spans_to_hypertable.py`.

```sql
SELECT create_hypertable(
    'azalea.ciq_market_cap',
    by_range('pricing_date', INTERVAL '1 year'),
    create_default_indexes => false
);
```

This prints `WARNING: column type "timestamp without time zone" used for
"pricing_date" does not follow best practices` -- expected, and safe to
ignore. Every azalea time column is a naive UTC timestamp by convention
(revision 54 removed the time zones), and S&P's `pricingDate` is itself a
plain date.

## 2. Configure columnstore, without a policy yet

Just the settings for now. The policy that actually converts chunks is added
in step 4, after the backfill -- the loader's `write_fn` deletes and
re-inserts each span it loads, and doing that against chunks a policy has
already compressed means decompressing them first, which would make the
backfill far slower.

- `segmentby = 'ciq_company_id'`: every query against this table is for one
  company or a set of them (the summary report's latest value, the risk
  model's per-company history), so segmenting by company lets a compressed
  chunk skip every company not asked for.
- `orderby = 'pricing_date DESC'`: within a company, rows sort by time, so
  consecutive values -- mostly identical, given the weekend carry-forward --
  sit next to each other and delta-encode to almost nothing. `DESC` matches
  the latest-value lookup.

```sql
ALTER TABLE azalea.ciq_market_cap SET (
    timescaledb.enable_columnstore = true,
    timescaledb.segmentby = 'ciq_company_id',
    timescaledb.orderby = 'pricing_date DESC'
);
```

Check that neither step created a columnstore policy on its own -- the
`CREATE TABLE ... WITH (tsdb.hypertable)` path used by the linkup runbooks
does this by default (see `1_convert_linkup_soc_to_hypertable.md`). This
should return no rows:

```sql
SELECT job_id, proc_name, config
FROM timescaledb_information.jobs
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'ciq_market_cap';
```

If it does return one, remove it until step 4:
`CALL remove_columnstore_policy('azalea.ciq_market_cap', if_exists => true);`

## 3. Backfill

Run the loader's full history once, with the same arguments its schedule
uses:

```
argo submit --from cronworkflow/ciq -n main --entrypoint market-cap
```

Then check the row count is in the region of the ~101M estimated above:

```sql
SELECT count(*), min(pricing_date), max(pricing_date), count(DISTINCT ciq_company_id)
FROM azalea.ciq_market_cap;
```

## 4. Add the columnstore policy

`after => 30 days`: a chunk is converted once its whole range is more than
30 days old. The loader re-writes the last `settling-period` (7 days) on
every run, so this keeps every chunk it writes to in rowstore, with margin.

Chunk boundaries aren't calendar years: Timescale aligns a `1 year`
interval to fixed 365-day steps counted from the Unix epoch, so this table's
chunks run from `1999-07-28`, and the chunk current at the time of writing
spans 2026-03-03 to 2027-03-03. Each chunk is therefore compressed 30 days
after its own end date -- early April, at the moment -- rather than at a
calendar year end.

```sql
CALL add_columnstore_policy('azalea.ciq_market_cap', after => INTERVAL '30 days');
```

Adding the policy runs it straight away, not just on its schedule, so the
backfilled history is converted without any further step -- when this was
first run, it converted all 27 past chunks (17GB) in 1m20s. Check it has
finished before moving on:

```sql
SELECT js.last_run_started_at, js.last_run_status, js.last_run_duration
FROM timescaledb_information.jobs j
JOIN timescaledb_information.job_stats js USING (job_id)
WHERE j.hypertable_schema = 'azalea' AND j.hypertable_name = 'ciq_market_cap';
```

If it failed partway, re-run it with `CALL run_job(<job_id>)` -- it converts
one chunk per transaction and skips chunks already converted. `run_job`
runs in the foreground, blocking the calling session until it's done.

## 5. Verify

Every chunk except the current year's should be converted:

```sql
SELECT chunk_name, range_start, range_end, is_compressed
FROM timescaledb_information.chunks
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'ciq_market_cap'
ORDER BY range_start;
```

And the saving:

```sql
SELECT pg_size_pretty(before_compression_total_bytes) AS before,
       pg_size_pretty(after_compression_total_bytes)  AS after
FROM hypertable_columnstore_stats('azalea.ciq_market_cap');
```

When first run: 101,156,431 rows, 17GB -> 977MB (5.7%), and 1.24GB for the
whole table including the current rowstore chunk.

The covering index `ix_ciq_market_cap_ciq_company_id_pricing_date` only
serves rowstore chunks -- a converted chunk is read through its `segmentby`
column instead. That's why it stays worth having: the latest-value lookup
the summary report makes always lands in the current, rowstore chunk.

## Afterwards

Anything that re-writes old history -- e.g. a `reload` of `ciq/market_cap`
over past years -- now writes into converted chunks. TimescaleDB supports
that (DML on the columnstore), but it's much slower than writing to
rowstore; for a large re-load, decompress the affected chunks first
(`CALL convert_to_rowstore(chunk)`) and let the policy re-convert them.

## Reverting

Drop the policy and convert every chunk back to rowstore:

```sql
CALL remove_columnstore_policy('azalea.ciq_market_cap', if_exists => true);
SELECT decompress_chunk(c, if_compressed => true)
FROM show_chunks('azalea.ciq_market_cap') c;
```

Undoing the hypertable itself needs the copy-out-and-rename technique in
`72_convert_dataset_spans_to_hypertable.py`'s `downgrade()`. Or, if the data
can simply be re-loaded, downgrade past revision 124 -- its `downgrade()`
drops the table, hypertable and all -- then upgrade and re-run this
runbook from step 1.
