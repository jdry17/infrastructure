"""added gldr signal to stock screen

Revision ID: 139
Revises: 138
Create Date: 2026-10-15 13:06:47.754283

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '139'
down_revision = '138'
branch_labels = None
depends_on = None


# Written by hand: alembic does not manage materialized views, so a change to one is
# always the whole definition restated. This is revision 125's stock_screen with
# gldr, the Glassdoor ratings signal, pivoted in alongside the others. Built from
# the list of signals rather than spelled out per signal, so the upgrade and the
# downgrade differ only in that list.
#
# The universe graph only writes gldr once it has a row in the signals table (see
# graphs/universe/graph/postgres.py); until then its columns are just NULL.

_PREVIOUS_SIGNALS = ['appd', 'egmt', 'jobs', 'pmom', 'sent', 'webt']
_SIGNALS = sorted(_PREVIOUS_SIGNALS + ['gldr'])


def _stock_screen(signals) -> str:
    pivots = ",\n".join(
        f"            MAX(CASE WHEN sig.name = '{s}' AND sv.time = lr.t   THEN sv.value END) AS signal_{s},\n"
        f"            MAX(CASE WHEN sig.name = '{s}' AND sv.time = lr.t20 THEN sv.value END) AS signal_{s}_t20"
        for s in signals)
    selects = ",\n".join(
        f"        signal_{s},  signal_{s}  - signal_{s}_t20  AS signal_change_{s}"
        for s in signals)
    return f"""
    CREATE MATERIALIZED VIEW stock_screen AS
    WITH latest_run AS (
        SELECT DISTINCT ON (gr.graph_id)
            gr.id   AS graph_run_id,
            g.name  AS graph_name,
            (gr.metadata#>>'{{times,T}}')::timestamp    AS t,
            (gr.metadata#>>'{{times,T-20}}')::timestamp AS t20
        FROM graph_runs gr
        JOIN graphs g ON g.id = gr.graph_id
        WHERE gr.metadata ->> 'status' = 'SUCCEEDED'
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
{pivots}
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
{selects}
    FROM pivoted
"""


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


def _replace(signals) -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen")
    op.execute(_stock_screen(signals))
    _indexes(signals)


def upgrade() -> None:
    _replace(_SIGNALS)


def downgrade() -> None:
    _replace(_PREVIOUS_SIGNALS)
