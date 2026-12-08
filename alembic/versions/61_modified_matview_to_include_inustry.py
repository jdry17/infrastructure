"""modified matview to include inustry

Revision ID: 61
Revises: 60
Create Date: 2026-06-04 15:58:08.754085

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '61'
down_revision = '60'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen")

    op.execute("""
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
                SELECT DISTINCT ON (stock_id) stock_id, value AS ticker
                FROM stock_mappings_v2
                WHERE type = 'BLOOMBERG_TICKER'
                ORDER BY stock_id, end_time DESC NULLS FIRST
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
    """)

    op.execute("CREATE UNIQUE INDEX ix_stock_screen_stock_id          ON stock_screen (stock_id)")

    op.execute("CREATE INDEX ix_stock_screen_company_name             ON stock_screen (company_name)")
    op.execute("CREATE INDEX ix_stock_screen_ticker                   ON stock_screen (ticker)")
    op.execute("CREATE INDEX ix_stock_screen_exchange_code            ON stock_screen (exchange_code)")
    op.execute("CREATE INDEX ix_stock_screen_iso_country_code         ON stock_screen (iso_country_code)")
    op.execute("CREATE INDEX ix_stock_screen_universe_name            ON stock_screen (universe_name)")
    op.execute("CREATE INDEX ix_stock_screen_simple_industry          ON stock_screen (simple_industry_description)")

    for sig in ['appd', 'csco', 'gtrn', 'jobs', 'pmom', 'rddt', 'sfol', 'webt', 'wiki']:
        op.execute(f"CREATE INDEX ix_stock_screen_signal_{sig}        ON stock_screen (signal_{sig})")
        op.execute(f"CREATE INDEX ix_stock_screen_signal_change_{sig} ON stock_screen (signal_change_{sig})")


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen")

    op.execute("""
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
                SELECT DISTINCT ON (stock_id) stock_id, value AS ticker
                FROM stock_mappings_v2
                WHERE type = 'BLOOMBERG_TICKER'
                ORDER BY stock_id, end_time DESC NULLS FIRST
            ) lt ON lt.stock_id = s.id
            GROUP BY s.id, s.company_name, s.security_name,
                     e.symbol, e.iso_country_code, u.id, u.name, lt.ticker
        )
        SELECT
            stock_id, company_name, security_name, exchange_code,
            iso_country_code, universe_id, universe_name, ticker,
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
    """)

    op.execute("CREATE UNIQUE INDEX ix_stock_screen_stock_id          ON stock_screen (stock_id)")

    op.execute("CREATE INDEX ix_stock_screen_company_name             ON stock_screen (company_name)")
    op.execute("CREATE INDEX ix_stock_screen_ticker                   ON stock_screen (ticker)")
    op.execute("CREATE INDEX ix_stock_screen_exchange_code            ON stock_screen (exchange_code)")
    op.execute("CREATE INDEX ix_stock_screen_iso_country_code         ON stock_screen (iso_country_code)")
    op.execute("CREATE INDEX ix_stock_screen_universe_name            ON stock_screen (universe_name)")

    for sig in ['appd', 'csco', 'gtrn', 'jobs', 'pmom', 'rddt', 'sfol', 'webt', 'wiki']:
        op.execute(f"CREATE INDEX ix_stock_screen_signal_{sig}        ON stock_screen (signal_{sig})")
        op.execute(f"CREATE INDEX ix_stock_screen_signal_change_{sig} ON stock_screen (signal_change_{sig})")
