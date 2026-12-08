"""removed hardcoded signals from stock screen view

Revision ID: 148
Revises: 147
Create Date: 2026-10-23 16:07:40.578876

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '148'
down_revision = '147'
branch_labels = None
depends_on = None


# Written by hand: alembic does not manage materialized views. stock_screen (139)
# with its signals in one jsonb column, {name: {value, change}}, rather than a
# column pair per signal, so a signal added to or removed from the signals table
# reaches the screen at the next refresh, with no migration. Built alongside
# stock_screen rather than replacing it, so the website can move over first; a
# later revision drops stock_screen.
#
# No per-signal indexes, as 139 had: /screen counts every matching row with
# COUNT(*) OVER(), so its plan scans the whole view and sorts it whatever the
# indexes are, and 139's were never used.

_STOCK_SCREEN_V2 = """
    CREATE MATERIALIZED VIEW stock_screen_v2 AS
    WITH latest_run AS (
        SELECT DISTINCT ON (gr.graph_id)
            gr.id   AS graph_run_id,
            g.name  AS graph_name,
            (gr.metadata#>>'{times,T}')::timestamp    AS t,
            (gr.metadata#>>'{times,T-20}')::timestamp AS t20
        FROM graph_runs gr
        JOIN graphs g ON g.id = gr.graph_id
        WHERE gr.metadata ->> 'status' = 'SUCCEEDED'
        ORDER BY gr.graph_id, gr.snap DESC
    ),
    -- each stock's value of each signal at T and T-20, as 139's pivot took them
    stock_signals AS (
        SELECT
            s.id            AS stock_id,
            u.id            AS universe_id,
            sig.name,
            MAX(CASE WHEN sv.time = lr.t   THEN sv.value END) AS value,
            MAX(CASE WHEN sv.time = lr.t20 THEN sv.value END) AS value_t20
        FROM stocks_v2 s
        JOIN active_stocks_v2 a        ON a.stock_id = s.id AND a.active
        JOIN universe_exchanges_v2 ue  ON ue.exchange_id = s.exchange_id
        JOIN universes u               ON u.id = ue.universe_id
        JOIN latest_run lr             ON lr.graph_name = 'universe/' || LOWER(REPLACE(u.name, ' ', '_'))
        JOIN signal_values sv          ON sv.stock_id = s.id
                                      AND sv.graph_run_id = lr.graph_run_id
                                      AND sv.time IN (lr.t, lr.t20)
        JOIN signals sig               ON sig.id = sv.signal_id AND sig.type = 'STOCK'
        GROUP BY s.id, u.id, sig.name
    ),
    pivoted AS (
        SELECT
            stock_id,
            universe_id,
            jsonb_object_agg(name, jsonb_build_object(
                'value', value, 'change', value - value_t20)) AS signals
        FROM stock_signals
        GROUP BY stock_id, universe_id
    )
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
        p.signals
    FROM pivoted p
    JOIN stocks_v2 s               ON s.id = p.stock_id
    JOIN universes u               ON u.id = p.universe_id
    JOIN exchanges_v2 e            ON e.id = s.exchange_id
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
"""


def upgrade() -> None:
    op.execute(_STOCK_SCREEN_V2)

    # unique, so the view can be refreshed CONCURRENTLY
    op.execute("CREATE UNIQUE INDEX ix_stock_screen_v2_stock_id          ON stock_screen_v2 (stock_id)")

    op.execute("CREATE INDEX ix_stock_screen_v2_company_name             ON stock_screen_v2 (company_name)")
    op.execute("CREATE INDEX ix_stock_screen_v2_ticker                   ON stock_screen_v2 (ticker)")
    op.execute("CREATE INDEX ix_stock_screen_v2_bloomberg_figi           ON stock_screen_v2 (bloomberg_figi)")
    op.execute("CREATE INDEX ix_stock_screen_v2_exchange_code            ON stock_screen_v2 (exchange_code)")
    op.execute("CREATE INDEX ix_stock_screen_v2_iso_country_code         ON stock_screen_v2 (iso_country_code)")
    op.execute("CREATE INDEX ix_stock_screen_v2_universe_name            ON stock_screen_v2 (universe_name)")
    op.execute("CREATE INDEX ix_stock_screen_v2_simple_industry          ON stock_screen_v2 (simple_industry_description)")


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS stock_screen_v2")
