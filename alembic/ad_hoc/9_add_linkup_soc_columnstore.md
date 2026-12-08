# Add columnstore to azalea.linkup_soc

`linkup_soc` became a hypertable in `1_convert_linkup_soc_to_hypertable.md`:
73GB (40GB heap, 33GB indexes), 509 x 7-day chunks, measured 2026-09-28.
`enable_columnstore` is already on, but no `segmentby`/`orderby` is set,
no chunk is compressed and there's no policy. No companion migration: the
end state matches `sequel`.

- **`segmentby = 'company_id'`**: `ix_linkup_soc_company_id_thrudate` and
  the loader's `write_fn` (`company_id IN (...) AND thrudate` range) are both
  per company.
- **`orderby = 'soc_code, thrudate'`**: keeps each soc code's daily counts
  together, so dates and counts delta-encode well.
- **Batches are small-ish**: a 7-day chunk has ~1.4M rows over ~7.4k
  companies -- 105 rows per company at the median, 14 at p10. Longer chunks
  would compress better but need a full re-copy; not worth it.

## 1. Configure and test one chunk

Changing `segmentby`/`orderby` needs no chunk to be compressed yet, so do
this before step 2. `_hyper_11_1222_chunk` is 2025-05-29 to 2025-06-05.

```sql
ALTER TABLE azalea.linkup_soc SET (
    timescaledb.segmentby = 'company_id',
    timescaledb.orderby = 'soc_code, thrudate'
);

\timing on
CALL convert_to_columnstore('_timescaledb_internal._hyper_11_1222_chunk');

SELECT chunk_name,
       pg_size_pretty(before_compression_total_bytes) AS before,
       pg_size_pretty(after_compression_total_bytes)  AS after,
       round(100.0 * after_compression_total_bytes / before_compression_total_bytes, 1) AS pct
FROM chunk_columnstore_stats('azalea.linkup_soc')
WHERE after_compression_total_bytes IS NOT NULL;
```

The estimate is ~5-15% of the original size (no free text, and most of the
index goes). If it's much worse, undo with `CALL
convert_to_rowstore('_timescaledb_internal._hyper_11_1222_chunk');`, then
change the settings and re-test.

Multiply the `CALL`'s time by ~507 for how long step 2 takes.

## 2. Add the policy

`after => 14 days`: `soc-counts` re-writes the last 7 days
(`settling-period: 7D`) every run, so this keeps every chunk it writes to in
rowstore, with margin.

```sql
CALL add_columnstore_policy('azalea.linkup_soc', after => INTERVAL '14 days');
```

It runs immediately, as a background job, so a dropped connection doesn't
matter. Check it has finished (re-run failures with `CALL run_job(<job_id>)`,
which skips chunks already converted):

```sql
SELECT j.job_id, js.last_run_status, js.last_run_duration, js.job_status
FROM timescaledb_information.jobs j
JOIN timescaledb_information.job_stats js USING (job_id)
WHERE j.hypertable_schema = 'azalea' AND j.hypertable_name = 'linkup_soc';

SELECT count(*) FILTER (WHERE is_compressed) AS compressed, count(*) AS total
FROM timescaledb_information.chunks
WHERE hypertable_schema = 'azalea' AND hypertable_name = 'linkup_soc';

SELECT pg_size_pretty(before_compression_total_bytes) AS before,
       pg_size_pretty(after_compression_total_bytes)  AS after
FROM hypertable_columnstore_stats('azalea.linkup_soc');
```

## Afterwards

- `linkup_soc_aggregate` (real-time continuous aggregate) reads compressed
  chunks as normal; its refresh policy needs no change.
- A newly mapped company is backfilled from 2017 by `soc-counts`, which now
  writes into compressed chunks. That works, just slower than rowstore.

## Reverting

```sql
CALL remove_columnstore_policy('azalea.linkup_soc', if_exists => true);
SELECT decompress_chunk(c, if_compressed => true) FROM show_chunks('azalea.linkup_soc') c;
```
