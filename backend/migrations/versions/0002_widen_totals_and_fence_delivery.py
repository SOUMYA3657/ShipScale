"""Widen financial totals and identify each outbox lease."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_context().dialect.name == "postgresql":
        op.alter_column("orders", "total", existing_type=sa.Integer(), type_=sa.BigInteger())
        op.alter_column("payments", "amount", existing_type=sa.Integer(), type_=sa.BigInteger())
    op.add_column("outbox", sa.Column("lease_token", sa.String(32), nullable=True))


def downgrade():
    if op.get_context().dialect.name == "postgresql":
        op.alter_column("orders", "total", existing_type=sa.BigInteger(), type_=sa.Integer())
        op.alter_column("payments", "amount", existing_type=sa.BigInteger(), type_=sa.Integer())
    op.drop_column("outbox", "lease_token")
