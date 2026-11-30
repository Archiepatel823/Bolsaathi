"""Require fresh approval of saved delivery details for each checkout."""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('checkout_drafts', sa.Column('delivery_confirmed_at', sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column('checkout_drafts', 'delivery_confirmed_at')
