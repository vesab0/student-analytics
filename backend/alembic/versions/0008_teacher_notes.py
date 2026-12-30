from alembic import op
import sqlalchemy as sa

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ('action_plans', 'help_requests'):
        op.add_column(table, sa.Column('note', sa.String(length=2000), server_default='', nullable=False))


def downgrade() -> None:
    for table in ('action_plans', 'help_requests'):
        op.drop_column(table, 'note')
