"""add catches

Revision ID: a1c3e5f7b9d2
Revises: 3c221f7eb4fd
Create Date: 2026-12-16 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1c3e5f7b9d2'
down_revision = '3c221f7eb4fd'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('catches',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('location_id', sa.Integer(), nullable=False),
    sa.Column('species', sa.String(length=100), nullable=False),
    sa.Column('weight_kg', sa.Float(), nullable=False),
    sa.Column('length_cm', sa.Float(), nullable=False),
    sa.Column('caught_on', sa.Date(), nullable=False),
    sa.Column('image_url', sa.String(length=500), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('length_cm > 0', name='ck_catches_length'),
    sa.CheckConstraint('weight_kg > 0', name='ck_catches_weight'),
    sa.ForeignKeyConstraint(['location_id'], ['locations.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('catches', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_catches_location_id'), ['location_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_catches_user_id'), ['user_id'], unique=False)


def downgrade():
    with op.batch_alter_table('catches', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_catches_user_id'))
        batch_op.drop_index(batch_op.f('ix_catches_location_id'))

    op.drop_table('catches')
