# Refresh azalea.reddit_sentiment_aggregate

Companion to `114_create_azalea_reddit_sentiment_aggregate.py` and
`117_fixed_reddit_sentiment_mat_view.py` (which swapped the view's term
derivation from topics.name UNION ALIAS to REDDIT_TERM). Both create the view
`WITH NO DATA`, so it's empty until this refresh runs.

Unlike `linkup_analytics_aggregate`/`linkup_soc_aggregate`, this is a plain
materialized view, not a `timescaledb.continuous` aggregate: there's no
`materialized_only` union-with-live-data behavior, and no
`add_continuous_aggregate_policy` doing incremental refreshes afterward.
Before the first refresh, the view returns nothing at all -- not a partial
result -- and after any refresh it returns exactly what that refresh
computed, until the next one runs.

## Run the refresh

First refresh (view is empty, nothing is reading it yet, so a plain
`REFRESH` is fine -- it locks the view for the duration, but there's no
reader to block):

```sql
REFRESH MATERIALIZED VIEW azalea.reddit_sentiment_aggregate;
```

Every refresh after that should use `CONCURRENTLY` instead, so the
website's own queries against the view aren't blocked while it runs --
this is exactly what `ix_reddit_sentiment_aggregate_topic_id_time_covering`
being `UNIQUE` was for:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY azalea.reddit_sentiment_aggregate;
```

**Timing:** not measured directly for the full view. The only real data
point so far is one topic (topic_id 19, "titleist", 3 keys, ~60k scored
mentions) via the equivalent live query: 222ms, of which ~100ms was
resolving that one topic's own terms/subreddit mapping and ~97ms was
scanning `reddit_sentiment`. That per-topic figure doesn't extrapolate by
simply multiplying by topic count -- the view's own query resolves every
topic's terms and scans `reddit_sentiment` once, not once per topic -- and
`reddit_sentiment` is about to grow by orders of magnitude from the
reddit/sentiment loader's pending large run, so run this after that (or
whatever data volume you're refreshing against) and watch actual progress
via `pg_stat_activity` (`state`, `query_start`) from a second session
rather than assuming a duration going in.

## Verify

```sql
SELECT
    count(*) AS topic_day_rows,
    count(DISTINCT topic_id) AS distinct_topics,
    min(time) AS earliest_day,
    max(time) AS latest_day
FROM azalea.reddit_sentiment_aggregate;
```

Spot-check one topic against a manual calculation, e.g. topic 19
(titleist):

```sql
-- from the view
SELECT time, positive, negative
FROM azalea.reddit_sentiment_aggregate
WHERE topic_id = '19'
ORDER BY time;

-- computed directly, for comparison (see 117's migration for the full
-- topic_terms derivation this inlines)
WITH subreddits AS (
    SELECT from_value AS topic_id, to_value AS subreddit
    FROM mappings
    WHERE from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type = 'SUBREDDIT'
), terms AS (
    SELECT from_value AS topic_id, to_value AS term
    FROM mappings
    WHERE from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type = 'REDDIT_TERM'
), topic_terms AS (
    SELECT DISTINCT subreddits.topic_id, LOWER(subreddits.subreddit) AS subreddit,
           TRIM(REGEXP_REPLACE(REGEXP_REPLACE(UNACCENT(LOWER(terms.term)),
                               '[^a-z0-9\s]', '', 'g'), '\s+', ' ', 'g')) AS keyword
    FROM subreddits
    JOIN terms ON subreddits.topic_id = terms.topic_id
    WHERE subreddits.topic_id = '19'
), pairs AS (
    SELECT DISTINCT subreddit, keyword FROM topic_terms WHERE keyword <> ''
)
SELECT date_trunc('day', s.created_utc) AS time,
       SUM(s.sentiment) FILTER (WHERE s.sentiment > 0) AS positive,
       SUM(s.sentiment) FILTER (WHERE s.sentiment < 0) AS negative
FROM azalea.reddit_sentiment s
JOIN pairs p ON s.subreddit = p.subreddit AND s.keyword = p.keyword
GROUP BY 1
ORDER BY 1;
```

These two must match exactly.

## Ongoing refreshes

Nothing schedules this automatically -- unlike migration 104's
continuous-aggregate policy, a plain materialized view has no built-in
refresh cadence. Decide how this should be kept current (a cron/argo
workflow step, or triggered right after each reddit/sentiment loader run
finishes) before relying on this view for anything time-sensitive; until
then it only reflects whatever data existed as of the last manual
`REFRESH`.

## Reverting

Either migration's `downgrade()` drops and recreates the materialized view
(114's outright, 117's back to the ALIAS-based definition), which takes
this refreshed data with it either way -- a downgrade past 117 needs this
refresh run again afterward, same as a fresh `upgrade()` does.
