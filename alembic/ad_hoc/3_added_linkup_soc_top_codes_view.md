# Backfill azalea.linkup_soc_top_codes

Companion to `103_add_linkup_soc_top_codes_mat_view.py`, which creates
the view `WITH NO DATA` -- it's empty until this refresh runs.

Run after the migration, directly against the database:

```sql
REFRESH MATERIALIZED VIEW azalea.linkup_soc_top_codes;
```

Confirmed timing for the full system (all companies, all history): **~147
seconds**. Unlike `refresh_continuous_aggregate`, this is a single
all-or-nothing statement -- no per-batch commits, so it isn't resumable if
interrupted; if it fails partway, just re-run it, since `REFRESH MATERIALIZED
VIEW` (without `CONCURRENTLY`) replaces the view's contents atomically and
never leaves a partially-populated result visible.

## Ongoing refreshes

Rankings barely move day to day, so this doesn't need daily refreshing like
`linkup_soc_aggregate` does. Refresh it on a rare, separate schedule (e.g.
weekly) via:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY azalea.linkup_soc_top_codes;
```

`CONCURRENTLY` avoids locking out `employment.js`'s reads while it rebuilds
-- it can do this because the view already has a unique index
(`ix_linkup_soc_top_codes_company_id_code`, created by the migration).

## Reverting

`103_add_linkup_soc_top_codes_mat_view.py`'s `downgrade()` drops the
view outright, which takes this backfilled data with it -- no separate
reverse step needed here.
