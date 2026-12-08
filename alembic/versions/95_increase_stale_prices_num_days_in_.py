"""increase stale prices num days in active stocks view

Revision ID: 95
Revises: 94
Create Date: 2026-08-17 10:39:55.501075

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '95'
down_revision = '94'
branch_labels = None
depends_on = None

# Written by hand: alembic does not manage materialized views, so a change to one is
# always the whole definition restated.
#
# What changes: a stock counted as inactive once its last price was 30 days old, which
# drops a stock that only trades thinly, and drops every stock on an exchange closed for
# a long holiday. 300 days is past that -- it is the price history going stale rather
# than a gap in it. Nothing else about either view is touched, so the definitions below
# are revision 93's with the one interval widened, and the window is the only thing the
# two directions differ in.
#
# stock_screen selects from active_stocks_v2, so the pair has to be dropped and rebuilt
# together, the dependent first and the dependency last.

_ACTIVE_STOCKS = """
    CREATE MATERIALIZED VIEW active_stocks_v2 AS
    SELECT s.id AS stock_id, TRUE AS active
    FROM stocks_v2 s
    WHERE EXISTS (
        SELECT 1
        FROM mappings m
        WHERE m.from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID'
          AND m.from_value = s.id::text
          AND m.to_type = 'BLOOMBERG_TICKER'
          AND m.end_time IS NULL
    )
    AND s.ciq_trading_item_id IS NOT NULL
    AND EXISTS (
        SELECT 1
        FROM azalea.ciq_adj_prices p
        WHERE p.ciq_trading_item_id = s.ciq_trading_item_id
          AND p.time >= NOW() - INTERVAL '{days} days'
    )
"""

_STOCK_SCREEN = """
    CREATE MATERIALIZED VIEW stock_screen AS
    WITH latest_run AS (
        SELECT DISTINCT ON (gr.graph_id)
            gr.id   AS graph_run_id,
            g.name  AS graph_name,
            (gr.metadata#>>'{times,T}')::timestamp    AS t,
            (gr.metadata#>>'{times,T-20}')::timestamp AS t20
        FROM graph_runs gr
        JOIN graphs g ON g.id = gr.graph_id
        WHERE gr.metadata IS NOT NULL
        ORDER BY gr.graph_id, gr.snap DESC
    ),
    pivoted AS (
        SELECT
            s.id            AS stock_id,
            s.company_name,
            s.security_name,
            e.symbol        AS exchange_code,
            e.iso_country_code,
            u.id            AS universe_id,
            u.name          AS universe_name,
            lt.ticker,
            si.simple_industry_description,
            MAX(CASE WHEN sig.name = 'appd' AND sv.time = lr.t   THEN sv.value END) AS signal_appd,
            MAX(CASE WHEN sig.name = 'appd' AND sv.time = lr.t20 THEN sv.value END) AS signal_appd_t20,
            MAX(CASE WHEN sig.name = 'csco' AND sv.time = lr.t   THEN sv.value END) AS signal_csco,
            MAX(CASE WHEN sig.name = 'csco' AND sv.time = lr.t20 THEN sv.value END) AS signal_csco_t20,
            MAX(CASE WHEN sig.name = 'gtrn' AND sv.time = lr.t   THEN sv.value END) AS signal_gtrn,
            MAX(CASE WHEN sig.name = 'gtrn' AND sv.time = lr.t20 THEN sv.value END) AS signal_gtrn_t20,
            MAX(CASE WHEN sig.name = 'jobs' AND sv.time = lr.t   THEN sv.value END) AS signal_jobs,
            MAX(CASE WHEN sig.name = 'jobs' AND sv.time = lr.t20 THEN sv.value END) AS signal_jobs_t20,
            MAX(CASE WHEN sig.name = 'pmom' AND sv.time = lr.t   THEN sv.value END) AS signal_pmom,
            MAX(CASE WHEN sig.name = 'pmom' AND sv.time = lr.t20 THEN sv.value END) AS signal_pmom_t20,
            MAX(CASE WHEN sig.name = 'rddt' AND sv.time = lr.t   THEN sv.value END) AS signal_rddt,
            MAX(CASE WHEN sig.name = 'rddt' AND sv.time = lr.t20 THEN sv.value END) AS signal_rddt_t20,
            MAX(CASE WHEN sig.name = 'sfol' AND sv.time = lr.t   THEN sv.value END) AS signal_sfol,
            MAX(CASE WHEN sig.name = 'sfol' AND sv.time = lr.t20 THEN sv.value END) AS signal_sfol_t20,
            MAX(CASE WHEN sig.name = 'webt' AND sv.time = lr.t   THEN sv.value END) AS signal_webt,
            MAX(CASE WHEN sig.name = 'webt' AND sv.time = lr.t20 THEN sv.value END) AS signal_webt_t20,
            MAX(CASE WHEN sig.name = 'wiki' AND sv.time = lr.t   THEN sv.value END) AS signal_wiki,
            MAX(CASE WHEN sig.name = 'wiki' AND sv.time = lr.t20 THEN sv.value END) AS signal_wiki_t20
        FROM stocks_v2 s
        JOIN active_stocks_v2 a        ON a.stock_id = s.id AND a.active
        JOIN universe_exchanges_v2 ue  ON ue.exchange_id = s.exchange_id
        JOIN universes u               ON u.id = ue.universe_id
        JOIN exchanges_v2 e            ON e.id = s.exchange_id
        JOIN latest_run lr             ON lr.graph_name = 'universe/' || LOWER(REPLACE(u.name, ' ', '_'))
        JOIN signal_values sv          ON sv.stock_id = s.id
                                      AND sv.graph_run_id = lr.graph_run_id
                                      AND sv.time IN (lr.t, lr.t20)
        JOIN signals sig               ON sig.id = sv.signal_id AND sig.type = 'STOCK'
        LEFT JOIN (
            SELECT DISTINCT ON (m.from_value)
                   m.from_value::integer AS stock_id, m.to_value AS ticker
            FROM mappings m
            WHERE m.from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID'
              AND m.to_type = 'BLOOMBERG_TICKER'
            ORDER BY m.from_value, m.end_time DESC NULLS FIRST, m.to_value
        ) lt ON lt.stock_id = s.id
        LEFT JOIN ciq.ciq_simple_industry si ON si.simple_industry_id = s.ciq_simple_industry_id
        GROUP BY s.id, s.company_name, s.security_name,
                 e.symbol, e.iso_country_code, u.id, u.name, lt.ticker,
                 si.simple_industry_description
    )
    SELECT
        stock_id, company_name, security_name, exchange_code,
        iso_country_code, universe_id, universe_name, ticker,
        simple_industry_description,
        signal_appd,  signal_appd  - signal_appd_t20  AS signal_change_appd,
        signal_csco,  signal_csco  - signal_csco_t20  AS signal_change_csco,
        signal_gtrn,  signal_gtrn  - signal_gtrn_t20  AS signal_change_gtrn,
        signal_jobs,  signal_jobs  - signal_jobs_t20  AS signal_change_jobs,
        signal_pmom,  signal_pmom  - signal_pmom_t20  AS signal_change_pmom,
        signal_rddt,  signal_rddt  - signal_rddt_t20  AS signal_change_rddt,
        signal_sfol,  signal_sfol  - signal_sfol_t20  AS signal_change_sfol,
        signal_webt,  signal_webt  - signal_webt_t20  AS signal_change_webt,
        signal_wiki,  signal_wiki  - signal_wiki_t20  AS signal_change_wiki
    FROM pivoted
"""

_SIGNALS = ['appd', 'csco', 'gtrn', 'jobs', 'pmom', 'rddt', 'sfol', 'webt', 'wiki']


def _replace(days: int) -> None:
    """Rebuilds both views, counting a stock active on prices within the given window."""
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS active_stocks_v2")

    op.execute(_ACTIVE_STOCKS.format(days=days))
    # unique index required for REFRESH CONCURRENTLY (non-blocking refreshes)
    op.execute("CREATE UNIQUE INDEX ON active_stocks_v2 (stock_id)")
    # partial index for fast active-only lookups
    op.execute("CREATE INDEX ON active_stocks_v2 (stock_id) WHERE active")

    op.execute(_STOCK_SCREEN)

    op.execute("CREATE UNIQUE INDEX ix_stock_screen_stock_id          ON stock_screen (stock_id)")

    op.execute("CREATE INDEX ix_stock_screen_company_name             ON stock_screen (company_name)")
    op.execute("CREATE INDEX ix_stock_screen_ticker                   ON stock_screen (ticker)")
    op.execute("CREATE INDEX ix_stock_screen_exchange_code            ON stock_screen (exchange_code)")
    op.execute("CREATE INDEX ix_stock_screen_iso_country_code         ON stock_screen (iso_country_code)")
    op.execute("CREATE INDEX ix_stock_screen_universe_name            ON stock_screen (universe_name)")
    op.execute("CREATE INDEX ix_stock_screen_simple_industry          ON stock_screen (simple_industry_description)")

    for sig in _SIGNALS:
        op.execute(f"CREATE INDEX ix_stock_screen_signal_{sig}        ON stock_screen (signal_{sig})")
        op.execute(f"CREATE INDEX ix_stock_screen_signal_change_{sig} ON stock_screen (signal_change_{sig})")


def upgrade() -> None:
    _replace(300)


def downgrade() -> None:
    _replace(30)
