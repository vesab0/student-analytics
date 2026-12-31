from alembic import op
import sqlalchemy as sa

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table('checkin_totals')


def downgrade() -> None:
    op.create_table('checkin_totals',
    sa.Column('checkin_id', sa.Integer(), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('option_code', sa.SmallInteger(), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('count', sa.Integer(), nullable=False),
    sa.CheckConstraint("source IN ('live','replay','sample')", name='ck_checkin_totals_source'),
    sa.CheckConstraint('count >= 0', name='ck_checkin_totals_count'),
    sa.ForeignKeyConstraint(['checkin_id'], ['checkins.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['question_id', 'option_code'], ['question_options.question_id', 'question_options.code'], ),
    sa.PrimaryKeyConstraint('checkin_id', 'question_id', 'option_code', 'source')
    )
