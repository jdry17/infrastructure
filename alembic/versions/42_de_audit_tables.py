"""de-audit tables

Revision ID: 42
Revises: 41
Create Date: 2026-05-20 10:29:34.936657

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '42'
down_revision = '41'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SELECT audit.deaudit_table('google_trends.invalid_periods');")
    op.execute("SELECT audit.deaudit_table('linkup.auxiliary');")
    op.execute("SELECT audit.deaudit_table('openfigi.exchanges');")
    op.execute("SELECT audit.deaudit_table('public.app_names');")
    op.execute("SELECT audit.deaudit_table('public.app_stores');")
    op.execute("SELECT audit.deaudit_table('public.dataset_key_labels');")
    op.execute("SELECT audit.deaudit_table('public.dataset_keys');")
    op.execute("SELECT audit.deaudit_table('public.datasets');")
    op.execute("SELECT audit.deaudit_table('public.exchanges_v2');")
    op.execute("SELECT audit.deaudit_table('public.linkup_company_names');")
    op.execute("SELECT audit.deaudit_table('public.metrics');")
    op.execute("SELECT audit.deaudit_table('public.mic_codes');")
    op.execute("SELECT audit.deaudit_table('public.mic_exchanges');")
    op.execute("SELECT audit.deaudit_table('public.signals');")
    op.execute("SELECT audit.deaudit_table('public.stock_exchanges');")
    op.execute("SELECT audit.deaudit_table('public.stock_mappings');")
    op.execute("SELECT audit.deaudit_table('public.stock_mappings_v2');")
    op.execute("SELECT audit.deaudit_table('public.stock_tickers');")
    op.execute("SELECT audit.deaudit_table('public.stock_topics');")
    op.execute("SELECT audit.deaudit_table('public.stocks');")
    op.execute("SELECT audit.deaudit_table('public.stocks_v2');")
    op.execute("SELECT audit.deaudit_table('public.tiktok_user_handles');")
    op.execute("SELECT audit.deaudit_table('public.topic_appmagic_apps');")
    op.execute("SELECT audit.deaudit_table('public.topic_apps');")
    op.execute("SELECT audit.deaudit_table('public.topic_domains');")
    op.execute("SELECT audit.deaudit_table('public.topic_glassdoor_employers');")
    op.execute("SELECT audit.deaudit_table('public.topic_instagram_usernames');")
    op.execute("SELECT audit.deaudit_table('public.topic_keywords');")
    op.execute("SELECT audit.deaudit_table('public.topic_linkup_companies');")
    op.execute("SELECT audit.deaudit_table('public.topic_perm_ids');")
    op.execute("SELECT audit.deaudit_table('public.topic_pinterest_terms');")
    op.execute("SELECT audit.deaudit_table('public.topic_subreddits');")
    op.execute("SELECT audit.deaudit_table('public.topic_tiktok_users');")
    op.execute("SELECT audit.deaudit_table('public.topic_wikipedia_pages');")
    op.execute("SELECT audit.deaudit_table('public.topic_youtube_channels');")
    op.execute("SELECT audit.deaudit_table('public.topics');")
    op.execute("SELECT audit.deaudit_table('public.universe_exchanges');")
    op.execute("SELECT audit.deaudit_table('public.universe_exchanges_v2');")
    op.execute("SELECT audit.deaudit_table('public.universes');")
    op.execute("SELECT audit.deaudit_table('public.user_sessions');")
    op.execute("SELECT audit.deaudit_table('public.user_starred_stocks');")
    op.execute("SELECT audit.deaudit_table('public.user_starred_topics');")
    op.execute("SELECT audit.deaudit_table('public.user_universes');")
    op.execute("SELECT audit.deaudit_table('public.users');")
    op.execute("SELECT audit.deaudit_table('public.youtube_channel_handles');")


def downgrade() -> None:
    op.execute("SELECT audit.audit_table('google_trends.invalid_periods', true, true);")
    op.execute("SELECT audit.audit_table('linkup.auxiliary', true, true);")
    op.execute("SELECT audit.audit_table('openfigi.exchanges', true, true);")
    op.execute("SELECT audit.audit_table('public.app_names', true, true);")
    op.execute("SELECT audit.audit_table('public.app_stores', true, true);")
    op.execute("SELECT audit.audit_table('public.dataset_key_labels', true, true);")
    op.execute("SELECT audit.audit_table('public.dataset_keys', true, true);")
    op.execute("SELECT audit.audit_table('public.datasets', true, true);")
    op.execute("SELECT audit.audit_table('public.exchanges_v2', true, true);")
    op.execute("SELECT audit.audit_table('public.linkup_company_names', true, true);")
    op.execute("SELECT audit.audit_table('public.metrics', true, true);")
    op.execute("SELECT audit.audit_table('public.mic_codes', true, true);")
    op.execute("SELECT audit.audit_table('public.mic_exchanges', true, true);")
    op.execute("SELECT audit.audit_table('public.signals', true, true);")
    op.execute("SELECT audit.audit_table('public.stock_exchanges', true, true);")
    op.execute("SELECT audit.audit_table('public.stock_mappings', true, true);")
    op.execute("SELECT audit.audit_table('public.stock_mappings_v2', true, true);")
    op.execute("SELECT audit.audit_table('public.stock_tickers', true, true);")
    op.execute("SELECT audit.audit_table('public.stock_topics', true, true);")
    op.execute("SELECT audit.audit_table('public.stocks', true, true);")
    op.execute("SELECT audit.audit_table('public.stocks_v2', true, true);")
    op.execute("SELECT audit.audit_table('public.tiktok_user_handles', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_appmagic_apps', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_apps', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_domains', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_glassdoor_employers', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_instagram_usernames', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_keywords', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_linkup_companies', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_perm_ids', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_pinterest_terms', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_subreddits', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_tiktok_users', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_wikipedia_pages', true, true);")
    op.execute("SELECT audit.audit_table('public.topic_youtube_channels', true, true);")
    op.execute("SELECT audit.audit_table('public.topics', true, true);")
    op.execute("SELECT audit.audit_table('public.universe_exchanges', true, true);")
    op.execute("SELECT audit.audit_table('public.universe_exchanges_v2', true, true);")
    op.execute("SELECT audit.audit_table('public.universes', true, true);")
    op.execute("SELECT audit.audit_table('public.user_sessions', true, true);")
    op.execute("SELECT audit.audit_table('public.user_starred_stocks', true, true);")
    op.execute("SELECT audit.audit_table('public.user_starred_topics', true, true);")
    op.execute("SELECT audit.audit_table('public.user_universes', true, true);")
    op.execute("SELECT audit.audit_table('public.users', true, true);")
    op.execute("SELECT audit.audit_table('public.youtube_channel_handles', true, true);")
