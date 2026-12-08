"""added bsnt signal to stock screen

Revision ID: 115
Revises: 114
Create Date: 2026-09-04 00:00:00.000000

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '115'
down_revision = '114'
branch_labels = None
depends_on = None

# Written by hand: alembic does not manage materialized views, so a change to one is
# always the whole definition restated. This is revision 112's stock_screen (the latest
# one -- bbg_figi is still here) with one added signal: bsnt, pivoted the same way every
# other signal already is. active_stocks_v2 is untouched, so only stock_screen needs to
# be dropped and rebuilt.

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
            lf.figi         AS bloomberg_figi,
            si.simple_industry_description,
            MAX(CASE WHEN sig.name = 'appd' AND sv.time = lr.t   THEN sv.value END) AS signal_appd,
            MAX(CASE WHEN sig.name = 'appd' AND sv.time = lr.t20 THEN sv.value END) AS signal_appd_t20,
            MAX(CASE WHEN sig.name = 'bsnt' AND sv.time = lr.t   THEN sv.value END) AS signal_bsnt,
            MAX(CASE WHEN sig.name = 'bsnt' AND sv.time = lr.t20 THEN sv.value END) AS signal_bsnt_t20,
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
        LEFT JOIN (
            SELECT DISTINCT ON (m.from_value)
                   m.from_value::integer AS stock_id, m.to_value AS figi
            FROM mappings m
            WHERE m.from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID'
              AND m.to_type = 'BLOOMBERG_FIGI'
            ORDER BY m.from_value, m.end_time DESC NULLS FIRST, m.to_value
        ) lf ON lf.stock_id = s.id
        LEFT JOIN ciq.ciq_simple_industry si ON si.simple_industry_id = s.ciq_simple_industry_id
        GROUP BY s.id, s.company_name, s.security_name,
                 e.symbol, e.iso_country_code, u.id, u.name, lt.ticker, lf.figi,
                 si.simple_industry_description
    )
    SELECT
        stock_id, company_name, security_name, exchange_code,
        iso_country_code, universe_id, universe_name, ticker, bloomberg_figi,
        simple_industry_description,
        signal_appd,  signal_appd  - signal_appd_t20  AS signal_change_appd,
        signal_bsnt,  signal_bsnt  - signal_bsnt_t20  AS signal_change_bsnt,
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

_PREVIOUS_STOCK_SCREEN = """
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
            lf.figi         AS bloomberg_figi,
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
        LEFT JOIN (
            SELECT DISTINCT ON (m.from_value)
                   m.from_value::integer AS stock_id, m.to_value AS figi
            FROM mappings m
            WHERE m.from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID'
              AND m.to_type = 'BLOOMBERG_FIGI'
            ORDER BY m.from_value, m.end_time DESC NULLS FIRST, m.to_value
        ) lf ON lf.stock_id = s.id
        LEFT JOIN ciq.ciq_simple_industry si ON si.simple_industry_id = s.ciq_simple_industry_id
        GROUP BY s.id, s.company_name, s.security_name,
                 e.symbol, e.iso_country_code, u.id, u.name, lt.ticker, lf.figi,
                 si.simple_industry_description
    )
    SELECT
        stock_id, company_name, security_name, exchange_code,
        iso_country_code, universe_id, universe_name, ticker, bloomberg_figi,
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

_SIGNALS = ['appd', 'bsnt', 'csco', 'gtrn', 'jobs', 'pmom', 'rddt', 'sfol', 'webt', 'wiki']
_PREVIOUS_SIGNALS = ['appd', 'csco', 'gtrn', 'jobs', 'pmom', 'rddt', 'sfol', 'webt', 'wiki']


def _indexes(signals) -> None:
    op.execute("CREATE UNIQUE INDEX ix_stock_screen_stock_id          ON stock_screen (stock_id)")

    op.execute("CREATE INDEX ix_stock_screen_company_name             ON stock_screen (company_name)")
    op.execute("CREATE INDEX ix_stock_screen_ticker                   ON stock_screen (ticker)")
    op.execute("CREATE INDEX ix_stock_screen_bloomberg_figi           ON stock_screen (bloomberg_figi)")
    op.execute("CREATE INDEX ix_stock_screen_exchange_code            ON stock_screen (exchange_code)")
    op.execute("CREATE INDEX ix_stock_screen_iso_country_code         ON stock_screen (iso_country_code)")
    op.execute("CREATE INDEX ix_stock_screen_universe_name            ON stock_screen (universe_name)")
    op.execute("CREATE INDEX ix_stock_screen_simple_industry          ON stock_screen (simple_industry_description)")

    for sig in signals:
        op.execute(f"CREATE INDEX ix_stock_screen_signal_{sig}        ON stock_screen (signal_{sig})")
        op.execute(f"CREATE INDEX ix_stock_screen_signal_change_{sig} ON stock_screen (signal_change_{sig})")


def upgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen")
    op.execute(_STOCK_SCREEN)
    _indexes(_SIGNALS)


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen")
    op.execute(_PREVIOUS_STOCK_SCREEN)
    _indexes(_PREVIOUS_SIGNALS)
