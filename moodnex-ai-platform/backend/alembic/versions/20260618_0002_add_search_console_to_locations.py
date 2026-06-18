"""add search console to locations

Revision ID: 20260618_0002
Revises: 20260520_0001
Create Date: 2026-06-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260618_0002"
down_revision: Union[str, None] = "20260520_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("locations", sa.Column("search_console_site_url", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("locations", "search_console_site_url")
