"""rejected submissions

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('rejected_submissions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('checkin_id', sa.Integer(), nullable=True),
    sa.Column('submission_id', sa.Uuid(), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('rejected_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['checkin_id'], ['checkins.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('submission_id', 'received_at', name='uq_rejected_submissions_message')
    )
    op.create_index(op.f('ix_rejected_submissions_checkin_id'), 'rejected_submissions', ['checkin_id'])


def downgrade() -> None:
    op.drop_index(op.f('ix_rejected_submissions_checkin_id'), table_name='rejected_submissions')
    op.drop_table('rejected_submissions')
