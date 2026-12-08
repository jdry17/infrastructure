"""migrated active stocks and stock_screen views off stock mappings table

Revision ID: 93
Revises: 92
Create Date: 2026-08-15 22:32:23.785728

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '93'
down_revision = '92'
branch_labels = None
depends_on = None

# Written by hand: alembic does not manage materialized views, so a change to one is
# always the whole definition restated.
#
# What changes: both views read a stock's bloomberg ticker, and both read it from
# stock_mappings_v2, which mappings replaced. Nothing else about either is touched --
# the same stocks are active for the same reason, and the screen returns the same
# columns -- so the two definitions below differ only in the subquery that finds the
# ticker. That is what the old table's last two readers were, so dropping it becomes
# possible once this has run.
#
# stock_screen selects from active_stocks_v2, so the pair has to be dropped and
# rebuilt together, the dependent first and the dependency last.

_ACTIVE_STOCKS = {
    "old": """
        CREATE MATERIALIZED VIEW active_stocks_v2 AS
        SELECT s.id AS stock_id, TRUE AS active
        FROM stocks_v2 s
        WHERE EXISTS (
            SELECT 1
            FROM stock_mappings_v2 m
            WHERE m.stock_id = s.id
              AND m.type = 'BLOOMBERG_TICKER'
              AND m.end_time IS NULL
        )
        AND s.ciq_trading_item_id IS NOT NULL
        AND EXISTS (
            SELECT 1
            FROM azalea.ciq_adj_prices p
            WHERE p.ciq_trading_item_id = s.ciq_trading_item_id
              AND p.time >= NOW() - INTERVAL '30 days'
        )
    """,
    # the stock is text on this side, so the integer is cast rather than the mapping
    "new": """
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
              AND p.time >= NOW() - INTERVAL '30 days'
        )
    """,
}

# the ticker a stock is shown under: the one it still holds where it has one, and
# otherwise the last it held. A stock can hold two at once -- a local line and a
# currency-qualified one, both ending the day it delisted -- so the value is ordered
# after the date as well, which the old query left to the scan
_TICKER = {
    "old": """
            SELECT DISTINCT ON (stock_id) stock_id, value AS ticker
            FROM stock_mappings_v2
            WHERE type = 'BLOOMBERG_TICKER'
            ORDER BY stock_id, end_time DESC NULLS FIRST
    """,
    "new": """
            SELECT DISTINCT ON (m.from_value)
                   m.from_value::integer AS stock_id, m.to_value AS ticker
            FROM mappings m
            WHERE m.from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID'
              AND m.to_type = 'BLOOMBERG_TICKER'
            ORDER BY m.from_value, m.end_time DESC NULLS FIRST, m.to_value
    """,
}

_STOCK_SCREEN = """
    CREATE MATERIALIZED VIEW stock_screen AS
    WITH latest_run AS (
        SELECT DISTINCT ON (gr.graph_id)
            gr.id   AS graph_run_id,
            g.name  AS graph_name,
            (gr.metadata#>>'{{times,T}}')::timestamp    AS t,
            (gr.metadata#>>'{{times,T-20}}')::timestamp AS t20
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
        {ticker}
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


def _replace(version: str) -> None:
    """Rebuilds both views on the given version of the ticker lookup."""
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS active_stocks_v2")

    op.execute(_ACTIVE_STOCKS[version])
    # unique index required for REFRESH CONCURRENTLY (non-blocking refreshes)
    op.execute("CREATE UNIQUE INDEX ON active_stocks_v2 (stock_id)")
    # partial index for fast active-only lookups
    op.execute("CREATE INDEX ON active_stocks_v2 (stock_id) WHERE active")

    op.execute(_STOCK_SCREEN.format(ticker=_TICKER[version]))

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
    _replace("new")


def downgrade() -> None:
    _replace("old")
