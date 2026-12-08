"""fixed index names

Revision ID: 55
Revises: 54
Create Date: 2026-06-02 09:58:28.792220

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '55'
down_revision = '54'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('ALTER TABLE signals RENAME CONSTRAINT uq_signals_name TO uq_signals_name_type')
    op.execute('ALTER TABLE stock_mappings_v2 RENAME CONSTRAINT uq_stock_mappings_v2_stock_id TO uq_stock_mappings_v2_stock_id_type_value_start_time_end_time')
    op.execute('ALTER TABLE topics RENAME CONSTRAINT uq_topics_name TO uq_topics_name_type')
    op.execute('ALTER TABLE user_starred_stocks RENAME CONSTRAINT uq_user_starred_stocks_user_id TO uq_user_starred_stocks_user_id_stock_id')
    op.execute('ALTER TABLE user_starred_topics RENAME CONSTRAINT uq_user_starred_topics_user_id TO uq_user_starred_topics_user_id_topic_id')
    op.execute('ALTER TABLE user_universes RENAME CONSTRAINT uq_user_universes_user_id TO uq_user_universes_user_id_universe_id')
    op.execute('ALTER INDEX azalea.ix_azalea_appmagic_rankings_store_id RENAME TO ix_appmagic_rankings_store_id_store_app_id')
    op.execute('ALTER INDEX azalea.ix_azalea_arctic_shift_subreddit RENAME TO ix_arctic_shift_subreddit')
    op.execute('ALTER INDEX azalea.ix_azalea_ciq_prices_ciq_trading_item_id RENAME TO ix_ciq_prices_ciq_trading_item_id')
    op.execute('ALTER INDEX azalea.ix_azalea_ciq_splits_ciq_trading_item_id RENAME TO ix_ciq_splits_ciq_trading_item_id')
    op.execute('ALTER INDEX azalea.ix_azalea_cisco_rankings_domain RENAME TO ix_cisco_rankings_domain')
    op.execute('ALTER INDEX azalea.ix_azalea_google_trends_keywords_hash RENAME TO ix_google_trends_keywords_hash_keyword')
    op.execute('ALTER INDEX azalea.ix_azalea_instagram_followers_username RENAME TO ix_instagram_followers_username')
    op.execute('ALTER INDEX azalea.ix_azalea_linkup_analytics_blevel RENAME TO ix_linkup_analytics_blevel')
    op.execute('ALTER INDEX azalea.ix_azalea_linkup_soc_company_id RENAME TO ix_linkup_soc_company_id')
    op.execute('ALTER INDEX azalea.ix_azalea_semrush_traffic_visits_domain RENAME TO ix_semrush_traffic_visits_domain')
    op.execute('ALTER INDEX azalea.ix_azalea_sensor_tower_downloads_store_app_id RENAME TO ix_sensor_tower_downloads_store_app_id')
    op.execute('ALTER INDEX azalea.ix_azalea_social_blade_instagram_username RENAME TO ix_social_blade_instagram_username')
    op.execute('ALTER INDEX azalea.ix_azalea_social_blade_tiktok_user_id RENAME TO ix_social_blade_tiktok_user_id')
    op.execute('ALTER INDEX azalea.ix_azalea_social_blade_youtube_channel_id RENAME TO ix_social_blade_youtube_channel_id')
    op.execute('ALTER INDEX azalea.ix_azalea_tiktok_stats_user_id RENAME TO ix_tiktok_stats_user_id')
    op.execute('ALTER INDEX azalea.ix_azalea_wikipedia_pageviews_project RENAME TO ix_wikipedia_pageviews_project_page')
    op.execute('ALTER INDEX azalea.ix_azalea_youtube_stats_channel_id RENAME TO ix_youtube_stats_channel_id')


def downgrade() -> None:
    op.execute('ALTER TABLE signals RENAME CONSTRAINT uq_signals_name_type TO uq_signals_name')
    op.execute('ALTER TABLE stock_mappings_v2 RENAME CONSTRAINT uq_stock_mappings_v2_stock_id_type_value_start_time_end_time TO uq_stock_mappings_v2_stock_id')
    op.execute('ALTER TABLE topics RENAME CONSTRAINT uq_topics_name_type TO uq_topics_name')
    op.execute('ALTER TABLE user_starred_stocks RENAME CONSTRAINT uq_user_starred_stocks_user_id_stock_id TO uq_user_starred_stocks_user_id')
    op.execute('ALTER TABLE user_starred_topics RENAME CONSTRAINT uq_user_starred_topics_user_id_topic_id TO uq_user_starred_topics_user_id')
    op.execute('ALTER TABLE user_universes RENAME CONSTRAINT uq_user_universes_user_id_universe_id TO uq_user_universes_user_id')
    op.execute('ALTER INDEX azalea.ix_appmagic_rankings_store_id_store_app_id RENAME TO ix_azalea_appmagic_rankings_store_id')
    op.execute('ALTER INDEX azalea.ix_arctic_shift_subreddit RENAME TO ix_azalea_arctic_shift_subreddit')
    op.execute('ALTER INDEX azalea.ix_ciq_prices_ciq_trading_item_id RENAME TO ix_azalea_ciq_prices_ciq_trading_item_id')
    op.execute('ALTER INDEX azalea.ix_ciq_splits_ciq_trading_item_id RENAME TO ix_azalea_ciq_splits_ciq_trading_item_id')
    op.execute('ALTER INDEX azalea.ix_cisco_rankings_domain RENAME TO ix_azalea_cisco_rankings_domain')
    op.execute('ALTER INDEX azalea.ix_google_trends_keywords_hash_keyword RENAME TO ix_azalea_google_trends_keywords_hash')
    op.execute('ALTER INDEX azalea.ix_instagram_followers_username RENAME TO ix_azalea_instagram_followers_username')
    op.execute('ALTER INDEX azalea.ix_linkup_analytics_blevel RENAME TO ix_azalea_linkup_analytics_blevel')
    op.execute('ALTER INDEX azalea.ix_linkup_soc_company_id RENAME TO ix_azalea_linkup_soc_company_id')
    op.execute('ALTER INDEX azalea.ix_semrush_traffic_visits_domain RENAME TO ix_azalea_semrush_traffic_visits_domain')
    op.execute('ALTER INDEX azalea.ix_sensor_tower_downloads_store_app_id RENAME TO ix_azalea_sensor_tower_downloads_store_app_id')
    op.execute('ALTER INDEX azalea.ix_social_blade_instagram_username RENAME TO ix_azalea_social_blade_instagram_username')
    op.execute('ALTER INDEX azalea.ix_social_blade_tiktok_user_id RENAME TO ix_azalea_social_blade_tiktok_user_id')
    op.execute('ALTER INDEX azalea.ix_social_blade_youtube_channel_id RENAME TO ix_azalea_social_blade_youtube_channel_id')
    op.execute('ALTER INDEX azalea.ix_tiktok_stats_user_id RENAME TO ix_azalea_tiktok_stats_user_id')
    op.execute('ALTER INDEX azalea.ix_wikipedia_pageviews_project_page RENAME TO ix_azalea_wikipedia_pageviews_project')
    op.execute('ALTER INDEX azalea.ix_youtube_stats_channel_id RENAME TO ix_azalea_youtube_stats_channel_id')
