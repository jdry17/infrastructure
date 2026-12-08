"""added indeed mappings types

Revision ID: 145
Revises: 144
Create Date: 2026-10-22 10:36:19.030308

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '145'
down_revision = '144'
branch_labels = None
depends_on = None


# Written by hand, as revisions 136 and 140 were: autogenerate never compares check
# constraints, so a change to MAPPING_TYPES in sequel produces an empty migration
# rather than this one. The expressions below are what that constant renders to,
# before and after, and have to be kept in step with it.
#
# What changes: a stock may map to an INDEED_COMPANY_URL, the path of its company's
# page on Indeed (e.g. /cmp/Vera-Bradley), and that url may be named by a
# HUMAN_READABLE_NAME mapping leaving it, as a Glassdoor employer can.
# indeed/companies writes both.
#
# Downgrading drops both, so any such rows written by then have to be deleted
# first, or the old constraints fail to validate against them.

_MAPPINGS = {
    "old": """(from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID' AND to_type IN ('BLOOMBERG_COMPOSITE_FIGI', 'BLOOMBERG_FIGI', 'BLOOMBERG_TICKER', 'GLASSDOOR_EMPLOYER_ID', 'GLOBALDATA_CDMS_ID', 'ISIN', 'LINKUP_COMPANY_ID', 'ORTHOGONAL_RESEARCH_TOPIC_ID')) OR (from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type IN ('APP_STORE_APP_ID', 'DOMAIN', 'FACEBOOK_USERNAME', 'INSTAGRAM_USERNAME', 'ISO_COUNTRY_CODE', 'KEYWORD', 'PINTEREST_TERM', 'PLAY_STORE_APP_ID', 'PRIMARY_SUBREDDIT', 'REDDIT_TERM', 'SUBREDDIT', 'TIKTOK_USER_ID', 'TWITTER_HANDLE', 'WIKIPEDIA_PAGE', 'YOUTUBE_CHANNEL_ID')) OR (from_type = 'APP_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'GLASSDOOR_EMPLOYER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'LINKUP_COMPANY_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'PLAY_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'TIKTOK_USER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'YOUTUBE_CHANNEL_ID' AND to_type IN ('HUMAN_READABLE_NAME'))""",
    "new": """(from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID' AND to_type IN ('BLOOMBERG_COMPOSITE_FIGI', 'BLOOMBERG_FIGI', 'BLOOMBERG_TICKER', 'GLASSDOOR_EMPLOYER_ID', 'GLOBALDATA_CDMS_ID', 'INDEED_COMPANY_URL', 'ISIN', 'LINKUP_COMPANY_ID', 'ORTHOGONAL_RESEARCH_TOPIC_ID')) OR (from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type IN ('APP_STORE_APP_ID', 'DOMAIN', 'FACEBOOK_USERNAME', 'INSTAGRAM_USERNAME', 'ISO_COUNTRY_CODE', 'KEYWORD', 'PINTEREST_TERM', 'PLAY_STORE_APP_ID', 'PRIMARY_SUBREDDIT', 'REDDIT_TERM', 'SUBREDDIT', 'TIKTOK_USER_ID', 'TWITTER_HANDLE', 'WIKIPEDIA_PAGE', 'YOUTUBE_CHANNEL_ID')) OR (from_type = 'APP_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'GLASSDOOR_EMPLOYER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'INDEED_COMPANY_URL' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'LINKUP_COMPANY_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'PLAY_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'TIKTOK_USER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'YOUTUBE_CHANNEL_ID' AND to_type IN ('HUMAN_READABLE_NAME'))""",
}

_PROTECTED = {
    "old": """from_type IN ('ORTHOGONAL_RESEARCH_STOCK_ID', 'ORTHOGONAL_RESEARCH_TOPIC_ID', 'APP_STORE_APP_ID', 'GLASSDOOR_EMPLOYER_ID', 'LINKUP_COMPANY_ID', 'PLAY_STORE_APP_ID', 'TIKTOK_USER_ID', 'YOUTUBE_CHANNEL_ID') AND (to_type IS NULL OR (from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID' AND to_type IN ('BLOOMBERG_COMPOSITE_FIGI', 'BLOOMBERG_FIGI', 'BLOOMBERG_TICKER', 'GLASSDOOR_EMPLOYER_ID', 'GLOBALDATA_CDMS_ID', 'ISIN', 'LINKUP_COMPANY_ID', 'ORTHOGONAL_RESEARCH_TOPIC_ID')) OR (from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type IN ('APP_STORE_APP_ID', 'DOMAIN', 'FACEBOOK_USERNAME', 'INSTAGRAM_USERNAME', 'ISO_COUNTRY_CODE', 'KEYWORD', 'PINTEREST_TERM', 'PLAY_STORE_APP_ID', 'PRIMARY_SUBREDDIT', 'REDDIT_TERM', 'SUBREDDIT', 'TIKTOK_USER_ID', 'TWITTER_HANDLE', 'WIKIPEDIA_PAGE', 'YOUTUBE_CHANNEL_ID')) OR (from_type = 'APP_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'GLASSDOOR_EMPLOYER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'LINKUP_COMPANY_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'PLAY_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'TIKTOK_USER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'YOUTUBE_CHANNEL_ID' AND to_type IN ('HUMAN_READABLE_NAME')))""",
    "new": """from_type IN ('ORTHOGONAL_RESEARCH_STOCK_ID', 'ORTHOGONAL_RESEARCH_TOPIC_ID', 'APP_STORE_APP_ID', 'GLASSDOOR_EMPLOYER_ID', 'INDEED_COMPANY_URL', 'LINKUP_COMPANY_ID', 'PLAY_STORE_APP_ID', 'TIKTOK_USER_ID', 'YOUTUBE_CHANNEL_ID') AND (to_type IS NULL OR (from_type = 'ORTHOGONAL_RESEARCH_STOCK_ID' AND to_type IN ('BLOOMBERG_COMPOSITE_FIGI', 'BLOOMBERG_FIGI', 'BLOOMBERG_TICKER', 'GLASSDOOR_EMPLOYER_ID', 'GLOBALDATA_CDMS_ID', 'INDEED_COMPANY_URL', 'ISIN', 'LINKUP_COMPANY_ID', 'ORTHOGONAL_RESEARCH_TOPIC_ID')) OR (from_type = 'ORTHOGONAL_RESEARCH_TOPIC_ID' AND to_type IN ('APP_STORE_APP_ID', 'DOMAIN', 'FACEBOOK_USERNAME', 'INSTAGRAM_USERNAME', 'ISO_COUNTRY_CODE', 'KEYWORD', 'PINTEREST_TERM', 'PLAY_STORE_APP_ID', 'PRIMARY_SUBREDDIT', 'REDDIT_TERM', 'SUBREDDIT', 'TIKTOK_USER_ID', 'TWITTER_HANDLE', 'WIKIPEDIA_PAGE', 'YOUTUBE_CHANNEL_ID')) OR (from_type = 'APP_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'GLASSDOOR_EMPLOYER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'INDEED_COMPANY_URL' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'LINKUP_COMPANY_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'PLAY_STORE_APP_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'TIKTOK_USER_ID' AND to_type IN ('HUMAN_READABLE_NAME')) OR (from_type = 'YOUTUBE_CHANNEL_ID' AND to_type IN ('HUMAN_READABLE_NAME')))""",
}


def _replace(version: str) -> None:
    """Swaps both constraints for the given version of the vocabulary."""
    # dropped before being added rather than renamed, since a check constraint is
    # validated against every existing row as it is created: an edge legal under
    # one version and not the other would fail here rather than silently persist
    op.drop_constraint("ck_mappings_types", "mappings", type_="check")
    op.create_check_constraint("ck_mappings_types", "mappings", _MAPPINGS[version])

    op.drop_constraint("ck_protected_mappings_types", "protected_mappings",
                       type_="check")
    op.create_check_constraint("ck_protected_mappings_types", "protected_mappings",
                               _PROTECTED[version])


def upgrade() -> None:
    _replace("new")


def downgrade() -> None:
    _replace("old")
