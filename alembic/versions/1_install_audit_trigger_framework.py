"""install audit trigger framework

Revision ID: 1
Revises: 
Create Date: 2025-12-16 10:20:56.949638

"""
from alembic import op
import sqlalchemy as sa
import pathlib


# revision identifiers, used by Alembic.
revision = '1'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    path = pathlib.Path(__file__).parent / ".." / "sql" / "audit.sql"
    op.execute(path.read_text())


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS audit CASCADE;")
