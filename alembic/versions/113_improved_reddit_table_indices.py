"""improved reddit table indices

Revision ID: 113
Revises: 112
Create Date: 2026-09-02 19:03:59.100647

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '113'
down_revision = '112'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # each statement commits on its own (autocommit_block), so a dropped
    # connection partway through doesn't roll back index builds already done
    with op.get_context().autocommit_block():
        op.drop_index(op.f('ix_reddit_mentions_subreddit_keyword'), table_name='reddit_mentions', schema='azalea')
        op.create_index(op.f('ix_reddit_mentions_subreddit_keyword_created_utc'), 'reddit_mentions', ['subreddit', 'keyword', 'created_utc'], unique=False, schema='azalea', postgresql_include=['kind', 'id'])
        op.drop_index(op.f('ix_reddit_sentiment_subreddit_keyword'), table_name='reddit_sentiment', schema='azalea')
        op.create_index(op.f('ix_reddit_sentiment_subreddit_keyword_kind_id'), 'reddit_sentiment', ['subreddit', 'keyword', 'kind', 'id'], unique=False, schema='azalea')


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.drop_index(op.f('ix_reddit_sentiment_subreddit_keyword_kind_id'), table_name='reddit_sentiment', schema='azalea')
        op.create_index(op.f('ix_reddit_sentiment_subreddit_keyword'), 'reddit_sentiment', ['subreddit', 'keyword'], unique=False, schema='azalea')
        op.drop_index(op.f('ix_reddit_mentions_subreddit_keyword_created_utc'), table_name='reddit_mentions', schema='azalea', postgresql_include=['kind', 'id'])
        op.create_index(op.f('ix_reddit_mentions_subreddit_keyword'), 'reddit_mentions', ['subreddit', 'keyword'], unique=False, schema='azalea')
