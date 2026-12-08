"""fixed azalea table indexes for faster reads

Revision ID: 99
Revises: 98
Create Date: 2026-08-21 12:48:56.603369

"""
import time
from contextlib import contextmanager

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '99'
down_revision = '98'
branch_labels = None
depends_on = None


@contextmanager
def _timed(label):
    # coarse progress marker between statements -- for real-time detail on
    # whichever CREATE INDEX is running right now, query
    # pg_stat_progress_create_index from another session while this runs
    print(f"[{time.strftime('%H:%M:%S')}] {label} ...", flush=True)
    start = time.time()
    yield
    print(f"[{time.strftime('%H:%M:%S')}] {label} done ({time.time() - start:.1f}s)", flush=True)


def upgrade() -> None:
    # CONCURRENTLY so these builds don't block the loaders currently writing
    # to these tables (a plain CREATE/DROP INDEX takes a lock that blocks
    # INSERT/UPDATE/DELETE for the duration of the build). Requires
    # autocommit_block since CONCURRENTLY can't run inside a transaction --
    # every statement below runs as its own auto-committed operation
    with op.get_context().autocommit_block():
        with _timed("ahrefs_traffic"):
            op.drop_index(op.f('ix_ahrefs_traffic_domain'), table_name='ahrefs_traffic', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_ahrefs_traffic_domain_time'), 'ahrefs_traffic', ['domain', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("app_downloads"):
            op.drop_index(op.f('ix_app_downloads_store_app_id'), table_name='app_downloads', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_app_downloads_store_app_id_time'), 'app_downloads', ['store_app_id', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("appmagic_rankings"):
            op.create_index(op.f('ix_appmagic_rankings_store_app_id_time'), 'appmagic_rankings', ['store_app_id', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("arctic_shift"):
            op.drop_index(op.f('ix_arctic_shift_subreddit'), table_name='arctic_shift', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_arctic_shift_subreddit_time'), 'arctic_shift', ['subreddit', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("cisco_rankings"):
            op.drop_index(op.f('ix_cisco_rankings_domain'), table_name='cisco_rankings', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_cisco_rankings_domain_time'), 'cisco_rankings', ['domain', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("cisco_traffic"):
            op.drop_index(op.f('ix_cisco_traffic_domain'), table_name='cisco_traffic', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_cisco_traffic_domain_time'), 'cisco_traffic', ['domain', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("google_trends"):
            op.drop_index(op.f('ix_google_trends_keywords_hash_keyword'), table_name='google_trends', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_google_trends_keywords_hash_geo_time'), 'google_trends', ['keywords_hash', 'geo', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("instagram_stats"):
            op.drop_index(op.f('ix_instagram_stats_username'), table_name='instagram_stats', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_instagram_stats_username_time'), 'instagram_stats', ['username', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("linkup_analytics"):
            op.drop_index(op.f('ix_linkup_analytics_blevel'), table_name='linkup_analytics', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_linkup_analytics_blevel_jobsdate'), 'linkup_analytics', ['blevel', 'jobsdate'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("linkup_soc"):
            op.drop_index(op.f('ix_linkup_soc_company_id'), table_name='linkup_soc', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_linkup_soc_company_id_thrudate'), 'linkup_soc', ['company_id', 'thrudate'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("social_blade_instagram"):
            op.drop_index(op.f('ix_social_blade_instagram_username'), table_name='social_blade_instagram', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_social_blade_instagram_username_time'), 'social_blade_instagram', ['username', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("social_blade_tiktok"):
            op.drop_index(op.f('ix_social_blade_tiktok_user_id'), table_name='social_blade_tiktok', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_social_blade_tiktok_user_id_time'), 'social_blade_tiktok', ['user_id', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("social_blade_youtube"):
            op.drop_index(op.f('ix_social_blade_youtube_channel_id'), table_name='social_blade_youtube', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_social_blade_youtube_channel_id_time'), 'social_blade_youtube', ['channel_id', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("tiktok_stats"):
            op.drop_index(op.f('ix_tiktok_stats_user_id'), table_name='tiktok_stats', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_tiktok_stats_user_id_time'), 'tiktok_stats', ['user_id', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("wikipedia_pageviews"):
            op.drop_index(op.f('ix_wikipedia_pageviews_project_page'), table_name='wikipedia_pageviews', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_wikipedia_pageviews_project_page_time'), 'wikipedia_pageviews', ['project', 'page', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("youtube_stats"):
            op.drop_index(op.f('ix_youtube_stats_channel_id'), table_name='youtube_stats', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_youtube_stats_channel_id_time'), 'youtube_stats', ['channel_id', 'time'], unique=False, schema='azalea', postgresql_concurrently=True)


def downgrade() -> None:
    with op.get_context().autocommit_block():
        with _timed("youtube_stats"):
            op.drop_index(op.f('ix_youtube_stats_channel_id_time'), table_name='youtube_stats', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_youtube_stats_channel_id'), 'youtube_stats', ['channel_id'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("wikipedia_pageviews"):
            op.drop_index(op.f('ix_wikipedia_pageviews_project_page_time'), table_name='wikipedia_pageviews', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_wikipedia_pageviews_project_page'), 'wikipedia_pageviews', ['project', 'page'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("tiktok_stats"):
            op.drop_index(op.f('ix_tiktok_stats_user_id_time'), table_name='tiktok_stats', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_tiktok_stats_user_id'), 'tiktok_stats', ['user_id'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("social_blade_youtube"):
            op.drop_index(op.f('ix_social_blade_youtube_channel_id_time'), table_name='social_blade_youtube', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_social_blade_youtube_channel_id'), 'social_blade_youtube', ['channel_id'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("social_blade_tiktok"):
            op.drop_index(op.f('ix_social_blade_tiktok_user_id_time'), table_name='social_blade_tiktok', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_social_blade_tiktok_user_id'), 'social_blade_tiktok', ['user_id'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("social_blade_instagram"):
            op.drop_index(op.f('ix_social_blade_instagram_username_time'), table_name='social_blade_instagram', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_social_blade_instagram_username'), 'social_blade_instagram', ['username'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("linkup_soc"):
            op.drop_index(op.f('ix_linkup_soc_company_id_thrudate'), table_name='linkup_soc', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_linkup_soc_company_id'), 'linkup_soc', ['company_id'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("linkup_analytics"):
            op.drop_index(op.f('ix_linkup_analytics_blevel_jobsdate'), table_name='linkup_analytics', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_linkup_analytics_blevel'), 'linkup_analytics', ['blevel'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("instagram_stats"):
            op.drop_index(op.f('ix_instagram_stats_username_time'), table_name='instagram_stats', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_instagram_stats_username'), 'instagram_stats', ['username'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("google_trends"):
            op.drop_index(op.f('ix_google_trends_keywords_hash_geo_time'), table_name='google_trends', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_google_trends_keywords_hash_keyword'), 'google_trends', ['keywords_hash', 'keyword'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("cisco_traffic"):
            op.drop_index(op.f('ix_cisco_traffic_domain_time'), table_name='cisco_traffic', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_cisco_traffic_domain'), 'cisco_traffic', ['domain'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("cisco_rankings"):
            op.drop_index(op.f('ix_cisco_rankings_domain_time'), table_name='cisco_rankings', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_cisco_rankings_domain'), 'cisco_rankings', ['domain'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("arctic_shift"):
            op.drop_index(op.f('ix_arctic_shift_subreddit_time'), table_name='arctic_shift', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_arctic_shift_subreddit'), 'arctic_shift', ['subreddit'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("appmagic_rankings"):
            op.drop_index(op.f('ix_appmagic_rankings_store_app_id_time'), table_name='appmagic_rankings', schema='azalea', postgresql_concurrently=True)
        with _timed("app_downloads"):
            op.drop_index(op.f('ix_app_downloads_store_app_id_time'), table_name='app_downloads', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_app_downloads_store_app_id'), 'app_downloads', ['store_app_id'], unique=False, schema='azalea', postgresql_concurrently=True)
        with _timed("ahrefs_traffic"):
            op.drop_index(op.f('ix_ahrefs_traffic_domain_time'), table_name='ahrefs_traffic', schema='azalea', postgresql_concurrently=True)
            op.create_index(op.f('ix_ahrefs_traffic_domain'), 'ahrefs_traffic', ['domain'], unique=False, schema='azalea', postgresql_concurrently=True)
