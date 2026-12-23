"""Add weight_entries table

Revision ID: a4c1e27b9d50
Revises: ddeef9637359
Create Date: 2026-12-23 08:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a4c1e27b9d50'
down_revision = 'ddeef9637359'
branch_labels = None
depends_on = None


def upgrade():
    # The app calls db.create_all() on startup, which includes running
    # `flask db upgrade`, so the table normally exists by now.
    if sa.inspect(op.get_bind()).has_table('weight_entries'):
        return

    op.create_table(
        'weight_entries',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('dog_id', sa.Integer(), sa.ForeignKey('dogs.id'), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('weight', sa.Float(), nullable=False),
        sa.Column('unit', sa.String(length=3), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_table('weight_entries')
